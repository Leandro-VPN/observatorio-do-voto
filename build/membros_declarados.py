"""Diagnóstico (30/11/2026): para cada pacote de log com mais de um logd.dat, grava por membro a profundidade, as seções
declaradas, os votos do dia e o tamanho. Serve para comparar a regra antiga e a nova de membros_da_secao contra o BU sem
reler os pacotes a cada tentativa. Uso: python build/membros_declarados.py <pleito> [procs]
Saída: build/membros_declarados_<pleito>.parquet (retomável por blocos em build/membros_declarados/<pleito>/)."""
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from auditabr.logs import SECTION_LINE, read_log_members  # noqa: E402
from baixa_pais import prioridade_baixa  # noqa: E402
from varredura_forense_logs import DIA, _votos_no_dia  # noqa: E402

W = ROOT / 'research' / 'varredura_forense' / 'logs'


def um(args):
    pleito, caminhos = args
    dia_b = DIA[pleito].encode()
    rows = []
    for c in caminhos:
        try:
            ms = read_log_members(Path(c).read_bytes())
        except Exception as exc:  # noqa: BLE001
            rows.append({'caminho': c, 'idx': -1, 'erro': repr(exc)[:200]})
            continue
        for i, (d, raw) in enumerate(ms):
            secs = sorted({int(s) for s in SECTION_LINE.findall(raw)})
            rows.append({'caminho': c, 'idx': i, 'depth': d, 'secoes': json.dumps(secs), 'votos_dia': _votos_no_dia(raw, dia_b),
                         'bytes': len(raw), 'logd_sha256': hashlib.sha256(raw).hexdigest(),
                         'primeira': raw[: raw.find(b'\n')].decode('latin-1')[:120] if b'\n' in raw else None, 'erro': None})
    return rows


def main():
    pleito = sys.argv[1]
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    con = duckdb.connect()
    cam = [r[0] for r in con.execute(f"""SELECT caminho FROM read_parquet('{(W / f'logs_{pleito}.parquet').as_posix()}')
                                         WHERE depth IS NOT NULL GROUP BY 1 HAVING count(*) > 1 ORDER BY 1""").fetchall()]
    pasta = ROOT / 'build' / 'membros_declarados' / pleito
    pasta.mkdir(parents=True, exist_ok=True)
    blocos = [cam[i:i + 500] for i in range(0, len(cam), 500)]
    pend = [(k, b) for k, b in enumerate(blocos) if not (pasta / f'{k:04d}.parquet').exists()]
    print(pleito, 'pacotes', len(cam), 'blocos', len(blocos), 'pendentes', len(pend), flush=True)
    with ProcessPoolExecutor(procs, initializer=prioridade_baixa) as ex:
        for (k, _), rows in zip(pend, ex.map(um, [(pleito, b) for _, b in pend])):
            tmp = pasta / f'{k:04d}.tmp'
            pd.DataFrame(rows).to_parquet(tmp, index=False)
            tmp.replace(pasta / f'{k:04d}.parquet')
            if k % 5 == 0:
                print(pleito, k + 1, '/', len(blocos), flush=True)
    d = pd.concat([pd.read_parquet(p) for p in sorted(pasta.glob('*.parquet'))], ignore_index=True)
    d.to_parquet(ROOT / 'build' / f'membros_declarados_{pleito}.parquet', index=False)
    print('== fim', pleito, len(d), 'membros', d.caminho.nunique(), 'pacotes', flush=True)


if __name__ == '__main__':
    main()
