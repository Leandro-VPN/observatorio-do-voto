"""Eventos de mesário com número de título nos logs das urnas (registro de presença e habilitação manual de eleitor).

Verificação acrescentada em 24/11/2026, DEPOIS do protocolo v1.0 (não é a priori): mede com que frequência o mesmo número de
título de mesário aparece em logs de seções diferentes, tema do esclarecimento da Justiça Eleitoral de 23/11/2026
("Repetição de título em logs de urnas não comprova existência de 'mesários virtuais'"). É descritiva: título repetido não
indica irregularidade por si só.

Dado pessoal: o número do título NÃO é gravado. Cada título vira um identificador HMAC-SHA256 (16 hex) com chave local em
build/sal_mesarios.key (fora do git); a mesma chave dá o mesmo identificador entre seções e pleitos, que é o que a contagem de
repetições precisa. Do número ficam só propriedades: quantidade de dígitos, dígitos verificadores válidos, código de UF do
título e a menor distância (dígitos diferentes) para outro título do mesmo log.

  mesarios_titulos.py passada <pleito> [--ufs AC,AL] [--limite N] [--procs 3]
Saída: research/varredura_forense/mesarios/<pleito>/part-<bloco>.parquet (uma linha por evento), retomável por bloco."""
import argparse
import hashlib
import hmac
import json
import re
import secrets
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import varredura_forense_logs as V  # noqa: E402

VERSAO = 'mesarios-1.0.0'
WORK = ROOT / 'research' / 'varredura_forense' / 'mesarios'
CHAVE = ROOT / 'build' / 'sal_mesarios.key'
MESARIO = 'es\xe1rio'.encode('latin-1')              # 'Mesário N registrado' e '... do mesário N'
NUM = re.compile(rb'\d{8,}')                           # título (12 dígitos nos logs de 2026)
PONTOS = re.compile(rb'\((\d+)\)\s*$')                 # '(N)' no fim: pontuação da comparação biométrica
DIG = re.compile(rb'\d+')
FASE = re.compile('Registrando mes\xe1rios (antes|durante|ap\xf3s) (?:da|a) vota'.encode('latin-1'))
COLS = ['pleito', 'uf', 'municipality', 'zone', 'section', 'arquivo', 'depth', 'papel', 'ts', 'app', 'evento', 'fase', 'tid',
        'digitos', 'dv_ok', 'uf_titulo', 'dist_min_log', 'titulos_no_log', 'pontos']


def chave():
    """Chave local do HMAC; criada uma única vez (apagar o arquivo muda todos os identificadores)."""
    if not CHAVE.exists():
        CHAVE.parent.mkdir(parents=True, exist_ok=True)
        CHAVE.write_bytes(secrets.token_bytes(32))
    return CHAVE.read_bytes()


def dv_valido(t):
    """Dígitos verificadores do título de eleitor (12 dígitos: 8 sequenciais, 2 de UF, 2 verificadores)."""
    if len(t) > 12 or not t.isdigit():
        return False
    t = t.zfill(12)
    d = [int(c) for c in t]
    uf = int(t[8:10])
    if not 1 <= uf <= 28:
        return False

    def resto(soma):
        r = soma % 11
        if r == 10:
            return 0
        return 1 if r == 0 and uf in (1, 2) else r      # SP e MG: resto 0 vira 1
    d1 = resto(sum(d[i] * (i + 2) for i in range(8)))
    d2 = resto(d[8] * 7 + d[9] * 8 + d1 * 9)
    return d[10] == d1 and d[11] == d2


def distancia(a, b):
    """Dígitos diferentes entre dois números de mesmo comprimento; uma troca de vizinhos conta 1; comprimentos
    diferentes: None."""
    if len(a) != len(b):
        return None
    dif = [i for i in range(len(a)) if a[i] != b[i]]
    if len(dif) == 2 and dif[1] == dif[0] + 1 and a[dif[0]] == b[dif[1]] and a[dif[1]] == b[dif[0]]:
        return 1
    return len(dif)


def eventos_do_log(raw, k):
    """Linhas do log que citam mesário com um número de 8+ dígitos. O modelo do evento troca todo número por '#'."""
    out, fase = [], None
    pos = raw.find(MESARIO)
    while pos >= 0:
        ini = raw.rfind(b'\n', 0, pos) + 1
        fim = raw.find(b'\n', pos)
        fim = len(raw) if fim < 0 else fim
        p = raw[ini:fim].rstrip(b'\r').split(b'\t')
        if len(p) >= 5:
            msg = p[4]
            f = FASE.search(msg)
            if f:
                fase = f.group(1).decode('latin-1')
            nums = NUM.findall(msg)
            if nums:
                pt = PONTOS.search(msg)
                t = nums[0].decode()
                out.append({'ts': p[0].decode('latin-1'), 'app': p[3].decode('latin-1'),
                            'evento': DIG.sub(b'#', msg).decode('latin-1'), 'fase': fase, '_t': t,
                            'pontos': int(pt.group(1)) if pt else None})
        pos = raw.find(MESARIO, fim)
    tits = sorted({e['_t'] for e in out})
    dist = {}
    for a in tits:
        ds = [x for x in (distancia(a, b) for b in tits if b != a) if x is not None]
        dist[a] = min(ds) if ds else None
    for e in out:
        t = e.pop('_t')
        e.update(tid=hmac.new(k, t.zfill(12).encode(), hashlib.sha256).hexdigest()[:16], digitos=len(t), dv_ok=dv_valido(t),
                 uf_titulo=int(t.zfill(12)[8:10]) if len(t) <= 12 else None, dist_min_log=dist[t], titulos_no_log=len(tits))
    return out


def processa_pacote(path, pleito, uf_pasta, k):
    path = Path(path)
    ident = V.nome_pacote(path.name, uf_pasta)
    if ident is None:
        return [], 'NOME_NAO_RECONHECIDO'
    base = {'pleito': pleito, 'uf': ident['uf'], 'municipality': ident['municipality'], 'zone': ident['zone'],
            'section': ident['section'], 'arquivo': path.name}
    try:
        membros = V.membros_da_secao(path.read_bytes(), V.DIA[pleito], section_hint=ident['section'])
    except Exception as exc:  # noqa: BLE001
        return [], 'PACOTE_ILEGIVEL: ' + repr(exc)[:120]
    rows = []
    for depth, papel, raw in membros:
        if papel != 'secao':
            continue
        rows += [{**base, 'depth': depth, 'papel': papel, **e} for e in eventos_do_log(raw, k)]
    return rows, None if membros else 'SEM_LOGD'


def _bloco(args):
    ch, pleito, itens, k = args
    rows, falhas = [], []
    for path, uf in itens:
        r, erro = processa_pacote(path, pleito, uf, k)
        rows += r
        if erro:
            falhas.append((Path(path).name, erro))
    return ch, rows, falhas, len(itens)


def passada(pleito, ufs=None, limite=None, procs=3, min_mb=700):
    pasta = WORK / pleito
    pasta.mkdir(parents=True, exist_ok=True)
    k = chave()
    itens, blocos = [], []
    for uf in ufs or V.ufs_do_pleito(pleito):
        d = V.lista_pacotes(pleito, uf)
        it = sorted(zip(d.path, d.uf))
        if limite:
            it = it[:max(limite - len(itens), 0)]
        itens += it
        blocos += [(V.chave_bloco(b), pleito, b, k) for b in (it[i:i + V.BLOCO] for i in range(0, len(it), V.BLOCO))]
    feitos = set()
    for rec in pasta.glob('part-*.json'):
        try:
            if json.loads(rec.read_text(encoding='utf-8')).get('versao') == VERSAO and rec.with_suffix('.parquet').exists():
                feitos.add(rec.stem[5:])
        except Exception:  # noqa: BLE001
            pass
    pend = [b for b in blocos if b[0] not in feitos]
    print(pleito, 'pacotes', len(itens), '| blocos', len(blocos), '| em cache', len(blocos) - len(pend), flush=True)
    t0, n_pac, n_ev = time.monotonic(), 0, 0
    with ProcessPoolExecutor(procs, initializer=V.prioridade_baixa) as ex:
        for i, (ch, rows, falhas, n) in enumerate(V._janela(ex, _bloco, pend, procs, min_mb), 1):
            tmp = pasta / f'part-{ch}.tmp'
            pd.DataFrame(rows, columns=COLS).to_parquet(tmp, index=False)
            tmp.replace(pasta / f'part-{ch}.parquet')
            (pasta / f'part-{ch}.json').write_text(json.dumps(
                {'versao': VERSAO, 'pleito': pleito, 'pacotes': n, 'eventos': len(rows), 'falhas': falhas},
                ensure_ascii=False), encoding='utf-8')            # o recibo por último: bloco sem recibo é relido
            n_pac += n
            n_ev += len(rows)
            if i % 10 == 0 or i == len(pend):
                el = time.monotonic() - t0
                print(f'{len(blocos) - len(pend) + i}/{len(blocos)} blocos | {n_pac} pacotes | {n_ev} eventos | {el / 60:.1f} min | '
                      f'{1000 * el / max(n_pac, 1):.0f} s por 1.000 pacotes', flush=True)
    print(json.dumps({'pleito': pleito, 'pacotes_listados': len(itens), 'blocos': len(blocos), 'lidos_agora': n_pac,
                      'eventos_agora': n_ev, 'minutos': round((time.monotonic() - t0) / 60, 1)}), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('fase', choices=['passada'])
    ap.add_argument('pleito', choices=V.PLEITOS)
    ap.add_argument('--ufs', default=None)
    ap.add_argument('--limite', type=int, default=None)
    ap.add_argument('--procs', type=int, default=3)
    a = ap.parse_args()
    passada(a.pleito, a.ufs.split(',') if a.ufs else None, a.limite, a.procs)


if __name__ == '__main__':
    main()
