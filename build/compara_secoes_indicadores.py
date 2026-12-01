"""Compara relatorios/fiscalizacao/secoes_indicadores_*.parquet (refeitos em nov/2026) com os do Release dados-2026-10-24-r2
(baixados em build/release_r2, SHA-256 conferido pelo manifesto). Conta, por coluna, as células diferentes (float com tolerância)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

K = ['uf', 'municipality', 'zone', 'section']
NOVO, ANT = Path('relatorios/fiscalizacao'), Path('build/release_r2')


def compara(e):
    a = pd.read_parquet(ANT / f'secoes_indicadores_{e}.parquet')
    n = pd.read_parquet(NOVO / f'secoes_indicadores_{e}.parquet')
    print(f'== {e}: antes {a.shape} | agora {n.shape}')
    so = sorted(set(a.columns) ^ set(n.columns))
    if so:
        print('   colunas só num lado:', so)
    m = a.merge(n, on=K, how='outer', suffixes=('_a', '_n'), indicator=True)
    print('   seções:', m._merge.value_counts().to_dict())
    b = m[m._merge == 'both']
    difs = {}
    for c in [c for c in a.columns if c in n.columns and c not in K]:
        x, y = b[c + '_a'], b[c + '_n']
        if pd.api.types.is_float_dtype(x) or pd.api.types.is_float_dtype(y):
            xv, yv = pd.to_numeric(x, errors='coerce').to_numpy(float), pd.to_numeric(y, errors='coerce').to_numpy(float)
            d = ~(np.isclose(xv, yv, rtol=1e-9, atol=1e-9, equal_nan=True))
        else:
            d = ~((x == y) | (x.isna() & y.isna())).to_numpy()
        if d.sum():
            difs[c] = int(d.sum())
    print('   colunas com diferença:', difs if difs else 'nenhuma')
    return m, difs


if __name__ == '__main__':
    for e in (sys.argv[1:] or ['P2022', 'P2022b', 'M2024', 'M2024b', 'P2026']):
        compara(e)
