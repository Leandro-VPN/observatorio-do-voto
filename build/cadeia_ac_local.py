"""Refaz só a conferência da cadeia de certificados (assinatura da AC do TSE sobre o certificado de cada urna) a partir dos
arquivos de assinatura que já estão no HD (research/assinaturas/<pleito>/<UF>/*.vscmr | *-vota.vsc).

Por quê: na conferência de integridade de 13 e 24/11/2026 a pasta research/integridade/ac (certificados das três ACs) não
existia (perdida com o F:), e cadeia_ok ficou vazio em todas as urnas. As demais colunas não dependem das ACs.

  cadeia_ac_local.py coleta [--procs 4]   -> build/cadeia_ac/<pleito>_<UF>.parquet (urna, cert_sha256, cadeia_ac, cadeia_ok)
  cadeia_ac_local.py aplica               -> preenche cadeia_ac/cadeia_ok em research/integridade/resultado, só onde o
                                             cert_sha256 conferido (arquivo local ou leitura remota de
                                             build/cadeia_ac_remota.py) é o mesmo que a conferência de integridade leu"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import integridade_lib as I  # noqa: E402
from baixa_pais import prioridade_baixa  # noqa: E402

ASSIN = ROOT / 'research' / 'assinaturas'
RES = ROOT / 'research' / 'integridade' / 'resultado'
OUT = ROOT / 'build' / 'cadeia_ac'
SUFIXOS = ('.vscmr', '-vota.vsc')


def _uf(args):
    pleito, uf = args
    rows = []
    with os.scandir(ASSIN / pleito / uf) as it:
        nomes = sorted(e.name for e in it if e.name.lower().endswith(SUFIXOS))
    for nome in nomes:
        stem = nome[:-len(next(s for s in SUFIXOS if nome.lower().endswith(s)))]
        row = {'pleito': pleito, 'uf': uf, 'urna': stem, 'cert_sha256': None, 'cadeia_ac': None, 'cadeia_ok': None, 'erro': None}
        try:
            der = I._find_cert_der((ASSIN / pleito / uf / nome).read_bytes())
            if der is None:
                row['erro'] = 'sem certificado'
            else:
                cert = I.load_cert(der)
                row['cert_sha256'] = cert.sha256
                row['cadeia_ac'], row['cadeia_ok'] = I.verify_chain(cert)
        except Exception as exc:  # noqa: BLE001
            row['erro'] = repr(exc)[:160]
        rows.append(row)
    tmp = OUT / f'{pleito}_{uf}.tmp'
    cols = ['pleito', 'uf', 'urna', 'cert_sha256', 'cadeia_ac', 'cadeia_ok', 'erro']          # pasta sem arquivos: tabela vazia
    pd.DataFrame(rows, columns=cols).astype({'cadeia_ok': 'boolean'}).to_parquet(tmp, index=False)
    tmp.replace(OUT / f'{pleito}_{uf}.parquet')
    ok = sum(r['cadeia_ok'] is True for r in rows)
    return pleito, uf, len(rows), ok, sum(r['erro'] is not None for r in rows)


def coleta(procs):
    assert len(I.ac_certs()) == 3, 'faltam os certificados das ACs em research/integridade/ac'
    OUT.mkdir(parents=True, exist_ok=True)
    todo = [(p.name, u.name) for p in sorted(ASSIN.iterdir()) if p.is_dir() for u in sorted(p.iterdir())
            if u.is_dir() and not (OUT / f'{p.name}_{u.name}.parquet').exists()]
    print('pastas pendentes:', len(todo), flush=True)
    with ProcessPoolExecutor(procs, initializer=prioridade_baixa) as ex:
        for pleito, uf, n, ok, err in ex.map(_uf, todo):
            print(pleito, uf, 'arquivos', n, 'cadeia ok', ok, 'erros', err, flush=True)


def aplica():
    # a validade da cadeia depende só do conteúdo do certificado: casa pelo SHA-256 do certificado (não pela urna). Assim
    # entram também os certificados lidos do zip do TSE por build/cadeia_ac_remota.py (um arquivo por certificado distinto)
    if not (OUT / 'remota.DONE').exists():
        print('falta a leitura remota (build/cadeia_ac_remota.py): nada aplicado', flush=True)
        raise SystemExit(2)
    c = pd.concat([pd.read_parquet(p) for p in sorted(OUT.glob('*.parquet'))], ignore_index=True)
    c = c[c.cert_sha256.notna() & c.cadeia_ok.notna()]
    g = c.groupby('cert_sha256').agg(_ac=('cadeia_ac', 'first'), _ok=('cadeia_ok', 'first'), n_ok=('cadeia_ok', 'nunique'),
                                     n_ac=('cadeia_ac', 'nunique'))
    assert (g.n_ok == 1).all() and (g.n_ac <= 1).all(), 'o mesmo certificado com dois resultados de cadeia'
    tot = {'certificados_conferidos': int(len(g)), 'arquivos': 0, 'urnas': 0, 'com_certificado': 0, 'preenchidas': 0, 'cadeia_ok': 0}
    for p in sorted(list(RES.glob('*/part-*.parquet')) + list(RES.glob('segundo_turno_2026_*.parquet'))):
        d = pd.read_parquet(p)
        if 'cert_sha256' not in d.columns:
            continue
        ok = d.cert_sha256.map(g._ok).astype('boolean')
        tem = ok.notna().to_numpy()
        d['cadeia_ok'] = d['cadeia_ok'].astype('boolean')
        d.loc[tem, 'cadeia_ok'] = ok[tem].to_numpy()
        d.loc[tem, 'cadeia_ac'] = d.cert_sha256.map(g._ac)[tem].to_numpy()
        tmp = p.with_suffix('.tmp')
        d.to_parquet(tmp, index=False)
        tmp.replace(p)
        tot['arquivos'] += 1
        tot['urnas'] += len(d)
        tot['com_certificado'] += int(d.cert_sha256.notna().sum())
        tot['preenchidas'] += int(tem.sum())
        tot['cadeia_ok'] += int((d.cadeia_ok == True).sum())  # noqa: E712
    (OUT / 'aplica.json').write_text(json.dumps(tot), encoding='utf-8')
    print(json.dumps(tot), flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'coleta':
        coleta(int(sys.argv[sys.argv.index('--procs') + 1]) if '--procs' in sys.argv else 4)
    else:
        aplica()
