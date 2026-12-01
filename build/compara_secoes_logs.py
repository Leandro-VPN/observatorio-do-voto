"""Compara secoes_<pleito>.parquet (base de logs por seção) antes e depois do repasse de 30/11/2026.
Uso: python build/compara_secoes_logs.py [pleitos...]"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
W = ROOT / 'research' / 'varredura_forense' / 'logs'
ANT = ROOT / 'build' / 'logs_antes_2026-11-30'
CH = ['uf', 'municipality', 'zone', 'section']

for pl in sys.argv[1:] or ['2026-t2', '2026-t1', '2022-t2', '2022-t1', '2024-t1', '2024-t2']:
    a = pd.read_parquet(ANT / f'secoes_{pl}.parquet').set_index(CH).sort_index()
    b = pd.read_parquet(W / f'secoes_{pl}.parquet').set_index(CH).sort_index()
    print(f'== {pl}: seções antes {len(a)} depois {len(b)} | só antes {len(a.index.difference(b.index))} | só depois {len(b.index.difference(a.index))}')
    ra, rb = (json.loads((d / f'resumo_{pl}.json').read_text(encoding='utf-8')) for d in (ANT, W))
    print('   status_bu antes', ra.get('status_bu'), '| depois', rb.get('status_bu'))
    print('   papel antes', ra.get('papel'), '| depois', rb.get('papel'))
    com = a.index.intersection(b.index)
    a, b = a.loc[com], b.loc[com]
    cols = [c for c in a.columns if c in b.columns]
    mud = {}
    linhas = pd.Series(False, index=com)
    for c in cols:
        x, y = a[c], b[c]
        dif = ~((x == y) | (x.isna() & y.isna()))
        dif = dif.fillna(True).astype(bool)
        if dif.any():
            mud[c] = int(dif.sum())
            linhas |= dif
    print('   seções com alguma coluna diferente:', int(linhas.sum()))
    print('   colunas:', dict(sorted(mud.items(), key=lambda kv: -kv[1])[:25]))
    chave = [c for c in ('votos_dia', 'n_logs', 'contingencia', 'status_bu', 'cat_manual', 'modelo_urna', 'ultimo_voto', 'primeiro_voto', 'abertura') if c in mud]
    m = pd.Series(False, index=com)
    for c in chave:
        x, y = a[c], b[c]
        m |= (~((x == y) | (x.isna() & y.isna()))).fillna(True).astype(bool)
    print('   seções com mudança em votos/n_logs/contingência/status/manual/modelo/horários:', int(m.sum()))
    d = a.loc[m, [c for c in ('votos_dia', 'n_logs', 'status_bu') if c in a]].join(b.loc[m, [c for c in ('votos_dia', 'n_logs', 'status_bu', 'contingencia') if c in b]], lsuffix='_antes', rsuffix='_depois')
    d.reset_index().to_csv(ROOT / 'build' / f'compara_secoes_logs_{pl}.csv', sep=';', index=False, encoding='utf-8-sig')
    pd.set_option('display.width', 250)
    print(d.head(15).to_string())
