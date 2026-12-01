"""Uso: compara_uf_sections_release.py <UF> [--prefeito]. uf_pipeline (ou analyze_office PREFEITO 2024 com --prefeito) (research/estados/<UF>/<pleito>/analysis/sections.parquet) x Release dados-2026-10-24-r2 (build/release_r2).
Antes do reidentify_logs, a diferença esperada é só nas seções sem log agora que no Release foram ligadas por PARSED_FILENAME."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
uf = sys.argv[1]
PLEITOS = ([('M2024', 'research/analysis/PREFEITO/{uf}/2024-t1'), ('M2024b', 'research/analysis/PREFEITO/{uf}/2024-t2')]
           if '--prefeito' in sys.argv else [(e, 'research/estados/{uf}/' + p) for e, p in [('P2022', '2022-t1'), ('P2022b', '2022-t2'), ('P2026', '2026-t1')]])
K = ['municipality', 'zone', 'section']
for e, p in PLEITOS:
    if not Path(p.format(uf=uf), 'analysis' if 'estados' in p else '', 'sections.parquet').exists():
        print(uf, e, 'sem sections.parquet'); continue
    a = pd.read_parquet(f'build/release_r2/secoes_indicadores_{e}.parquet'); a = a[a.uf == uf]
    n = pd.read_parquet(Path(p.format(uf=uf), 'analysis' if 'estados' in p else '', 'sections.parquet'))
    m = a.merge(n, on=K, how='outer', suffixes=('_a', '_n'), indicator=True)
    b = m[m._merge == 'both'].reset_index(drop=True)
    cols = [c for c in n.columns if c in a.columns and c not in K]
    qualquer = np.zeros(len(b), bool); difs = {}
    for c in cols:
        x, y = b[c + '_a'], b[c + '_n']
        try:
            d = ~np.isclose(pd.to_numeric(x).astype(float), pd.to_numeric(y).astype(float), rtol=1e-9, equal_nan=True)
        except Exception:
            d = ~((x.astype(str) == y.astype(str)) | (x.isna() & y.isna())).to_numpy()
        if d.sum(): difs[c] = int(d.sum()); qualquer |= d
    esperado = (b.member_n.isna() & b.member_a.notna() & (b.identity_status == 'PARSED_FILENAME')).to_numpy()
    print(uf, e, 'seções', m._merge.value_counts().to_dict(), '| colunas comparadas', len(cols), '| seções com diferença', int(qualquer.sum()),
          '| fora do esperado (reidentify)', int((qualquer & ~esperado).sum()), '| colunas', sorted(difs))
