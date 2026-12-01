import os, json
import numpy as np, pandas as pd
from scipy.stats import norm, multivariate_normal, mannwhitneyu, poisson
T = os.path.join(os.environ["TEMP"], "fech_novos")
M = pd.read_parquet(os.path.join(T, "c611_todas.parquet"))
M["dois"] = M.ext_pres & M.ext_gov
M["g"] = M.groupby(["ano", "uf", "predio"], sort=False).ngroup()


def loo_dev(num, den):
    """fração da seção menos a fração das OUTRAS seções do prédio"""
    sn = num.groupby(M.g).transform("sum"); sd = den.groupby(M.g).transform("sum")
    return num / den.where(den > 0) - (sn - num) / (sd - den).where((sd - den) > 0)


# terceiros no 1º turno: comparecimento menos os dois finalistas (inclui brancos e nulos), presidente e governador
M["terc_p"] = M.p_t1_comp - M.p_t1_A - M.p_t1_B
M["terc_g"] = M.p_t1_comp - M.t1_A - M.t1_B
M["tp_frac"] = M.terc_p / M.p_t1_comp; M["tg_frac"] = M.terc_g / M.p_t1_comp
M["tp_dev"] = 100 * loo_dev(M.terc_p, M.p_t1_comp); M["tg_dev"] = 100 * loo_dev(M.terc_g, M.p_t1_comp)
# desvio da fatia de A (entre A e B) em relação às outras seções do prédio, em cada turno
M["fa1_dev"] = 100 * loo_dev(M.p_t1_A, M.p_t1_A + M.p_t1_B); M["fa2_dev"] = 100 * loo_dev(M.p_t2_A, M.p_t2_A + M.p_t2_B)
M["fg1_dev"] = 100 * loo_dev(M.t1_A, M.t1_A + M.t1_B); M["fg2_dev"] = 100 * loo_dev(M.t2_A, M.t2_A + M.t2_B)
E = M[M.dois]
print("== terceiros no 1º turno (inclui brancos e nulos), % do comparecimento, seção menos demais do prédio ==")
for v, rot in (("tp_dev", "presidente"), ("tg_dev", "governador")):
    print(f"  {rot}: 81 → mediana do módulo {E[v].abs().median():.2f} p.p. (média com sinal {E[v].mean():+.2f}); demais → mediana do módulo {M[~M.dois][v].abs().median():.2f}; MW p = {mannwhitneyu(E[v].abs().dropna(), M[~M.dois][v].abs().dropna()).pvalue:.1e}")
    for ano, g in E.groupby("ano"):
        o = M[(M.ano == ano) & ~M.dois]
        print(f"     {ano}: 81 → mediana |.| {g[v].abs().median():.2f}, média com sinal {g[v].mean():+.2f} | demais mediana |.| {o[v].abs().median():.2f} | fração de terceiros: 81 {100 * g[v[:2] + '_frac'].median():.1f}% × demais {100 * o[v[:2] + '_frac'].median():.1f}%")
print("== em qual turno a seção difere do prédio (fatia de A entre A e B, p.p., módulo; mediana) ==")
for ano, g in E.groupby("ano"):
    o = M[(M.ano == ano) & ~M.dois]
    print(f"  {ano}: presidente 1T {g.fa1_dev.abs().median():.1f} / 2T {g.fa2_dev.abs().median():.1f} (demais {o.fa1_dev.abs().median():.1f} / {o.fa2_dev.abs().median():.1f}) | governador 1T {g.fg1_dev.abs().median():.1f} / 2T {g.fg2_dev.abs().median():.1f} (demais {o.fg1_dev.abs().median():.1f} / {o.fg2_dev.abs().median():.1f})")
print("  nas 81: |desvio 1T| > |desvio 2T| para presidente em %d; para governador em %d" % ((E.fa1_dev.abs() > E.fa2_dev.abs()).sum(), (E.fg1_dev.abs() > E.fg2_dev.abs()).sum()))
# ---- previsão: z explicado pela composição do 1º turno. Resíduo de z depois de tirar a parte linear em desvios do 1º turno; recontar
res = []
tot = dict(obs0=0, obs1=0, cop1=0.0, perm1=0.0, ind1=0.0)
def q2(x, y, r): return float(multivariate_normal(mean=[0, 0], cov=[[1, r], [r, 1]]).cdf([x, y]))
for (ano, uf), m in M.groupby(["ano", "uf"]):
    m = m.dropna(subset=["tp_dev", "tg_dev", "fa1_dev", "fg1_dev"]).copy()
    X = np.column_stack([np.ones(len(m)), m.tp_dev, m.tg_dev, m.fa1_dev, m.fg1_dev, m.tp_dev * m.fa1_dev, m.tg_dev * m.fg1_dev])
    r2 = {}
    for z in ("z_pres", "z_gov"):
        b, *_ = np.linalg.lstsq(X, m[z].to_numpy(), rcond=None)
        m[z + "_r"] = m[z] - X @ b
        r2[z] = 1 - m[z + "_r"].var() / m[z].var()
    A, B = m.z_pres_r.abs() > 3 * m.z_pres_r.std(), m.z_gov_r.abs() > 3 * m.z_gov_r.std()
    A0, B0 = m.z_pres.abs() > 3 * m.z_pres.std(), m.z_gov.abs() > 3 * m.z_gov.std()
    N = len(m); rs = m[["z_pres_r", "z_gov_r"]].rank().corr().iloc[0, 1]; rg = 2 * np.sin(np.pi * rs / 6)
    tp, tg = 3 * m.z_pres_r.std(), 3 * m.z_gov_r.std()
    pa = {+1: (m.z_pres_r > tp).mean(), -1: (m.z_pres_r < -tp).mean()}; pb = {+1: (m.z_gov_r > tg).mean(), -1: (m.z_gov_r < -tg).mean()}
    cop = sum(N * q2(norm.ppf(pa[a]), norm.ppf(pb[b_]), rg * a * b_) for a in (1, -1) for b_ in (1, -1) if pa[a] > 0 and pb[b_] > 0)
    beta = np.polyfit(m.z_pres_r, m.z_gov_r, 1); e = np.sort((m.z_gov_r - np.polyval(beta, m.z_pres_r)).to_numpy()); mu = np.polyval(beta, m.z_pres_r[A].to_numpy())
    perm = float(sum((np.searchsorted(e, -tg - x, side="left") + (len(e) - np.searchsorted(e, tg - x, side="right"))) / len(e) for x in mu))
    res.append(dict(ano=ano, uf=uf, n=N, r2_pres=r2["z_pres"], r2_gov=r2["z_gov"], rho_antes=float(np.corrcoef(m.z_pres, m.z_gov)[0, 1]), rho_depois=float(np.corrcoef(m.z_pres_r, m.z_gov_r)[0, 1]),
                    nos_dois_antes=int((A0 & B0).sum()), nos_dois_depois=int((A & B).sum()), indep_depois=float(A.sum() * B.sum() / N), copula_depois=float(cop), perm_depois=perm,
                    das_originais_ainda=int((A & B & A0 & B0).sum())))
r = pd.DataFrame(res)
print(r.round(3).to_string(index=False))
print("TOTAL antes %d | depois %d | independência %.1f | cópula %.1f | permutação %.1f | P(X>=obs | cópula) = %.3g | das 81 originais ainda extremas nos dois: %d" % (
    r.nos_dois_antes.sum(), r.nos_dois_depois.sum(), r.indep_depois.sum(), r.copula_depois.sum(), r.perm_depois.sum(), poisson.sf(r.nos_dois_depois.sum() - 1, r.copula_depois.sum()), r.das_originais_ainda.sum()))
print(r.groupby("ano")[["nos_dois_antes", "nos_dois_depois", "indep_depois", "copula_depois", "perm_depois"]].sum().round(1).to_string())
r.to_csv(os.path.join(T, "c611c_ajustado.csv"), sep=";", decimal=",", index=False, encoding="utf-8-sig")
# sinal: z_pres × desvio de terceiros
for ano, g in M.groupby("ano"):
    print(ano, "corr(z_pres, tp_dev) %.3f | corr(z_gov, tg_dev) %.3f | corr(z_pres, fa1_dev) %.3f | corr(z_gov, fg1_dev) %.3f" % (g[["z_pres", "tp_dev"]].corr().iloc[0, 1], g[["z_gov", "tg_dev"]].corr().iloc[0, 1], g[["z_pres", "fa1_dev"]].corr().iloc[0, 1], g[["z_gov", "fg1_dev"]].corr().iloc[0, 1]))
