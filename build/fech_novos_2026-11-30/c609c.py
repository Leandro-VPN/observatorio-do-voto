import numpy as np, pandas as pd
from comum import painel, fe, fmt
P = {a: painel(a) for a in (2022, 2026)}
out = []
for a in (2022, 2026):
    d = P[a].dropna(subset=["fatia_a", "swing", "dcomp", "manual"]).copy()
    r = fe(d.dcomp, d.fatia_a, d.predio); print(a, "dcomp ~ fatia_a | prédio:", fmt(*r, ["fatia_a"]))
    r = fe(d.dcomp, d[["fatia_a", "posto_num"]], d.predio); print(a, "dcomp ~ fatia_a + posto | prédio:", fmt(*r, ["fatia_a", "posto"]))
    x = d[["fatia_a", "dcomp", "swing", "manual"]]; x = x - x.groupby(d.predio).transform("mean")
    print(a, "dp dentro do prédio: fatia_a %.2f dcomp %.2f swing %.2f manual %.2f" % tuple(x.std()))
    for uf, s in d.groupby("uf"):
        if len(s) < 1000: continue
        y = s[["fatia_a", "dcomp", "swing", "manual"]]; y = (y - y.groupby(s.predio).transform("mean")).rank().corr()
        out.append((a, uf, len(s), y.loc["fatia_a", "dcomp"], y.loc["swing", "manual"], y.loc["fatia_a", "manual"]))
t = pd.DataFrame(out, columns=["ano", "uf", "n", "fa_dc", "sw_man", "fa_man"])
w = t.pivot(index="uf", columns="ano", values=["fa_dc", "sw_man", "fa_man"]).round(3)
print(w.to_string())
for v in ("fa_dc", "sw_man", "fa_man"):
    a, b = w[(v, 2022)], w[(v, 2026)]
    print(v, "UFs:", len(w), "| 2026 > 2022 em", int((b > a).sum()), "| positivas 2022:", int((a > 0).sum()), "2026:", int((b > 0).sum()), "| mediana 2022 %.3f 2026 %.3f" % (a.median(), b.median()))
