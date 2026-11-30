"""Integridade do 2º turno de 2026 nas UFs que NÃO estavam na conferência de outubro (que cobriu as 14 UFs do sistema de
resultados): manifesto assinado (-vota.vsc) × log × BU, só com arquivos do HD — sem rede.

  manifesto: research/assinaturas/2026-t2/<UF>/<stem>-vota.vsc
  log:       research/segundo_turno_2026/logs/<UF>/<stem>-log.jez
  BU:        research/bu_urna/2026-t2/<UF>/part-*.parquet (bu_raw)

Mesma função da conferência original (integridade_lib.check_urn). Saída em pasta SEPARADA, para não alterar os números
"como antes": research/integridade/resultado_t2_demais_ufs/segundo_turno_2026_<UF>.parquet (retomável por UF).
  integridade_t2_local.py [UF ...] [--threads 6]"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import integridade_lib as I  # noqa: E402

BASE = ROOT / 'research'
OUT = BASE / 'integridade' / 'resultado_t2_demais_ufs'
FEITAS = {'BA', 'CE', 'MG', 'PA', 'PB', 'PE', 'PI', 'PR', 'RJ', 'RN', 'RS', 'SC', 'SE', 'SP'}


def uf_(uf, threads):
    dest = OUT / f'segundo_turno_2026_{uf}.parquet'
    if dest.exists():
        print(uf, 'JA CONCLUIDO', flush=True)
        return
    logdir, mandir = BASE / 'segundo_turno_2026' / 'logs' / uf, BASE / 'assinaturas' / '2026-t2' / uf
    bu = pd.concat([pd.read_parquet(p, columns=['stem', 'bu_raw']) for p in sorted((BASE / 'bu_urna' / '2026-t2' / uf).glob('part-*.parquet'))],
                   ignore_index=True)
    assert bu.stem.is_unique, f'{uf}: stem repetido em bu_urna'
    bus = dict(zip(bu.stem, bu.bu_raw))
    stems = sorted({p.name[:-len('-vota.vsc')] for p in mandir.glob('*-vota.vsc')} | set(bus))

    def job(stem):
        row = {'urna': stem, 'log_nome': stem + '-log.jez', 'log_local': False, 'bu_local': stem in bus}
        try:
            mp = mandir / (stem + '-vota.vsc')
            if not mp.exists():
                row['erro'] = 'sem arquivo de assinatura no HD'
                return row
            files = {}
            lp = logdir / row['log_nome']
            if lp.exists():
                files['log'] = lp.read_bytes()
                row['log_local'] = True
            if bus.get(stem) is not None:
                files['bu'] = bytes(bus[stem])
            row.update(I.check_urn(mp.read_bytes(), files))
        except Exception as exc:  # noqa: BLE001
            row['erro'] = repr(exc)[:200]
        return row

    t0 = time.monotonic()
    with ThreadPoolExecutor(threads) as ex:
        rows = list(ex.map(job, stems))
    df = pd.DataFrame(rows)
    df.insert(0, 'uf', uf)
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix('.tmp')
    df.to_parquet(tmp, index=False)
    tmp.replace(dest)

    def n(c):
        return int(df[c].eq(True).sum()) if c in df else 0
    print(uf, 'CONCLUIDO urnas', len(df), '| manifesto', n('manifest_ok'), '| cadeia', n('cadeia_ok'), '| log hash', n('log_hash_ok'),
          '| log assin', n('log_assinatura_ok'), '| bu hash', n('bu_hash_ok'), '| bu assin', n('bu_assinatura_ok'),
          '| erro', int(df.erro.notna().sum()) if 'erro' in df else 0, f'| {(time.monotonic() - t0) / 60:.1f} min', flush=True)


def main():
    threads = int(sys.argv[sys.argv.index('--threads') + 1]) if '--threads' in sys.argv else 6
    assert len(I.ac_certs()) == 3, 'faltam os certificados das ACs em research/integridade/ac'
    pedidas = [a for a in sys.argv[1:] if a.isalpha() and len(a) == 2]
    ufs = pedidas or sorted(p.name for p in (BASE / 'assinaturas' / '2026-t2').iterdir() if p.is_dir() and p.name not in FEITAS)
    for uf in ufs:
        uf_(uf, threads)


if __name__ == '__main__':
    main()
