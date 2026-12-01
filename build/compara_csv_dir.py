"""Compara os CSVs de uma pasta de referência (ex.: Release r2 descompactado) com os refeitos.
Uso: python build/compara_csv_dir.py <pasta_anterior> <pasta_nova>
Para cada CSV da referência: linhas, colunas e células diferentes (números com tolerância 1e-9 relativa), depois de
ordenar as duas tabelas pelas mesmas colunas (a ordem das linhas não conta)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def ler(p):
    for enc in ('utf-8-sig', 'latin-1'):
        for sep in (',', ';'):
            try:
                d = pd.read_csv(p, sep=sep, encoding=enc, low_memory=False)
                if d.shape[1] > 1:
                    return d
            except Exception:
                pass
    return pd.read_csv(p, encoding='utf-8-sig', low_memory=False)


def compara(a, n):
    so = sorted(set(a.columns) ^ set(n.columns))
    cols = [c for c in a.columns if c in n.columns]
    a, n = a[cols].copy(), n[cols].copy()
    k = [str(c) for c in cols]
    a.columns, n.columns = k, k
    key = lambda d: d.astype(object).where(d.notna(), '').map(str).agg('|'.join, axis=1)
    a = a.loc[key(a).sort_values().index].reset_index(drop=True)
    n = n.loc[key(n).sort_values().index].reset_index(drop=True)
    if len(a) != len(n):
        return so, None
    difs = {}
    for c in k:
        x, y = a[c], n[c]
        xn, yn = pd.to_numeric(x, errors='coerce'), pd.to_numeric(y, errors='coerce')
        if xn.notna().sum() == x.notna().sum() and yn.notna().sum() == y.notna().sum():
            d = ~np.isclose(xn.to_numpy(float), yn.to_numpy(float), rtol=1e-9, atol=1e-9, equal_nan=True)
        else:
            d = ~((x.astype(str) == y.astype(str)) | (x.isna() & y.isna())).to_numpy()
        if d.sum():
            difs[c] = int(d.sum())
    return so, difs


def main(ant, novo):
    ant, novo = Path(ant), Path(novo)
    for p in sorted(ant.rglob('*.csv')):
        q = novo / p.relative_to(ant)
        if not q.exists():
            print(f'{p.relative_to(ant)}: AUSENTE no refeito')
            continue
        a, n = ler(p), ler(q)
        so, difs = compara(a, n)
        tag = 'IDÊNTICO' if (not so and difs == {} and a.shape == n.shape) else 'DIFERENTE'
        print(f'{p.relative_to(ant)}: {tag} antes {a.shape} agora {n.shape}'
              + (f' | colunas só num lado {so}' if so else '')
              + ('' if difs is None or not difs else f' | células diferentes {difs}')
              + (' | nº de linhas difere' if difs is None else ''))


if __name__ == '__main__':
    main(*sys.argv[1:3])
