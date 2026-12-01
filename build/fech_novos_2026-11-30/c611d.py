import os
import numpy as np, pandas as pd
from scipy.stats import norm, multivariate_normal
T = os.path.join(os.environ["TEMP"], "fech_novos")
M = pd.read_parquet(os.path.join(T, "c611_todas.parquet"))
M["dois"] = M.ext_pres & M.ext_gov
def q2(x, y, r): return float(multivariate_normal(mean=[0, 0], cov=[[1, r], [r, 1]]).cdf([x, y]))
# razão observado / cópula gaussiana por limiar: a dependência na cauda é contínua ou as 81 são um grupo à parte?
lin = []
for k in (1.5, 2.0, 2.5, 3.0, 3.5):
    obs = cop = ind = perm = 0.0
    for (ano, uf), m in M.groupby(["ano", "uf"]):
        N = len(m); tp, tg = k * m.z_pres.std(), k * m.z_gov.std()
        A, B = m.z_pres.abs() > tp, m.z_gov.abs() > tg
        rs = m[["z_pres", "z_gov"]].rank().corr().iloc[0, 1]; rg = 2 * np.sin(np.pi * rs / 6)
        pa = {+1: (m.z_pres > tp).mean(), -1: (m.z_pres < -tp).mean()}; pb = {+1: (m.z_gov > tg).mean(), -1: (m.z_gov < -tg).mean()}
        cop += sum(N * q2(norm.ppf(pa[a]), norm.ppf(pb[b]), rg * a * b) for a in (1, -1) for b in (1, -1) if pa[a] > 0 and pb[b] > 0)
        beta = np.polyfit(m.z_pres, m.z_gov, 1); e = np.sort((m.z_gov - np.polyval(beta, m.z_pres)).to_numpy()); mu = np.polyval(beta, m.z_pres[A].to_numpy())
        perm += float(sum((np.searchsorted(e, -tg - x, side="left") + (len(e) - np.searchsorted(e, tg - x, side="right"))) / len(e) for x in mu))
        obs += (A & B).sum(); ind += A.sum() * B.sum() / N
    lin.append((k, int(obs), ind, cop, perm, obs / ind, obs / cop, obs / perm))
t = pd.DataFrame(lin, columns=["limiar_dp", "observado", "independencia", "copula", "permutacao", "obs/indep", "obs/copula", "obs/perm"])
print(t.round(2).to_string(index=False))
t.to_csv(os.path.join(T, "c611d_por_limiar.csv"), sep=";", decimal=",", index=False, encoding="utf-8-sig")
# por ano no limiar 2 e 2.5
for k in (2.0, 2.5, 3.0):
    for ano, Y in M.groupby("ano"):
        obs = cop = 0.0
        for uf, m in Y.groupby("uf"):
            N = len(m); tp, tg = k * m.z_pres.std(), k * m.z_gov.std(); A, B = m.z_pres.abs() > tp, m.z_gov.abs() > tg
            rs = m[["z_pres", "z_gov"]].rank().corr().iloc[0, 1]; rg = 2 * np.sin(np.pi * rs / 6)
            pa = {+1: (m.z_pres > tp).mean(), -1: (m.z_pres < -tp).mean()}; pb = {+1: (m.z_gov > tg).mean(), -1: (m.z_gov < -tg).mean()}
            cop += sum(N * q2(norm.ppf(pa[a]), norm.ppf(pb[b]), rg * a * b) for a in (1, -1) for b in (1, -1) if pa[a] > 0 and pb[b] > 0); obs += (A & B).sum()
        print(f"  limiar {k} dp, {ano}: observado {int(obs)}, cópula {cop:.1f}, razão {obs / cop:.2f}")
# posição da seção no prédio (número) nas 81
M["g"] = M.groupby(["ano", "uf", "predio"], sort=False).ngroup()
M["posto"] = M.groupby("g").section.rank(pct=True); M["n_pr"] = M.groupby("g").section.transform("size"); M["ultima"] = M.section == M.groupby("g").section.transform("max")
M["primeira"] = M.section == M.groupby("g").section.transform("min")
for ano, g in M.groupby("ano"):
    e, o = g[g.dois], g[~g.dois]
    print(f"{ano}: posto do número no prédio — 81: média {e.posto.mean():.2f}, última do prédio {100 * e.ultima.mean():.0f}%, primeira {100 * e.primeira.mean():.0f}% | demais: média {o.posto.mean():.2f}, última {100 * o.ultima.mean():.0f}%, primeira {100 * o.primeira.mean():.0f}% | seções no prédio (mediana) {e.n_pr.median():.0f} × {o.n_pr.median():.0f}")
e = M[M.dois]
print("tipo de urna 2T nas 81:", e.tipo_urna_g2.value_counts(dropna=False).to_dict())
print("z máximos:", e.z_pres.abs().max().round(1), e.z_gov.abs().max().round(1), "| medianas |z|:", e.z_pres.abs().median().round(2), e.z_gov.abs().median().round(2))
