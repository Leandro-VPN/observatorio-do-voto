import os, json
import numpy as np, pandas as pd
from scipy.stats import binomtest, mannwhitneyu, poisson
T = os.path.join(os.environ["TEMP"], "fech_novos")
M = pd.read_parquet(os.path.join(T, "c611_todas.parquet"))
M["dois"] = M.ext_pres & M.ext_gov
E = M[M.dois].copy(); O = M[~M.dois]
print("seções:", len(M), "| extremas nos dois:", len(E), dict(E.groupby("ano").size()))
print(E.groupby(["ano", "uf"]).size().to_string())
res = {"n": int(len(E))}
# ---- votos
E["p_validos2"] = E.p_t2_A + E.p_t2_B; E["g_validos2"] = E.t2_A + E.t2_B
print("votos nas 81: comparecimento 2T %d | 1T %d | válidos presidente 2T %d | válidos governador (2 finalistas) 2T %d | aptos 2T %d | mediana comp 2T %.0f" % (
    E.p_t2_comp.sum(), E.p_t1_comp.sum(), E.p_validos2.sum(), E.g_validos2.sum(), E.p_t2_aptos.sum(), E.p_t2_comp.median()))
print(E.groupby("ano")[["p_t2_comp", "p_t1_comp", "p_validos2"]].sum().to_string())
res["votos"] = dict(comp2=int(E.p_t2_comp.sum()), comp1=int(E.p_t1_comp.sum()), validos_pres2=int(E.p_validos2.sum()), por_ano={int(a): int(v) for a, v in E.groupby("ano").p_t2_comp.sum().items()}, mediana=float(E.p_t2_comp.median()))
# ---- (b) comparecimento e aptos
def desc(s, nome):
    print(f"  {nome}: 81 → mediana {s[M.dois].median():.3f}, p90 {s[M.dois].quantile(.9):.3f} | demais → mediana {s[~M.dois].median():.3f}, p90 {s[~M.dois].quantile(.9):.3f} | MW p = {mannwhitneyu(s[M.dois].dropna(), s[~M.dois].dropna()).pvalue:.2e}")
M["abs_dcomp_dev"] = M.dcomp_dev.abs(); M["abs_rel_comp"] = M.rel_comp.abs(); M["abs_dcomp"] = M.dcomp_p.abs()
print("(b)")
desc(M.abs_dcomp_dev, "|variação do comparecimento − mediana do prédio| (p.p.)")
desc(M.abs_rel_comp, "|comparecimento 2T/1T − 1|")
desc(M.dcomp_p, "variação do comparecimento (p.p.), com sinal")
desc(M.p_t2_aptos.astype(float), "aptos 2T")
for nome, col in (("aptos mudou entre turnos", M.daptos != 0), ("agregação mudou entre turnos (BWEB gov)", M.agreg_mudou), ("tem agregadas em algum turno", M.tem_agreg), ("urna efetivada diferente entre turnos", M.urna_mudou),
                  ("|var. comp. − mediana do prédio| > 5 p.p.", M.abs_dcomp_dev > 5), ("|var. comp. − mediana do prédio| > 10 p.p.", M.abs_dcomp_dev > 10), ("|comp 2T/1T − 1| > 10%", M.abs_rel_comp > 0.10)):
    for ano in (None, 2014, 2018, 2022):
        s = M if ano is None else M[M.ano == ano]
        a, b = col[s.index][s.dois], col[s.index][~s.dois]
        print(f"  {nome} [{ano or 'todos'}]: nas extremas {int(a.sum())}/{len(a)} = {100 * a.mean():.1f}% | demais {100 * b.mean():.2f}%")
        if ano is None:
            res[nome] = [int(a.sum()), int(len(a)), float(100 * a.mean()), float(100 * b.mean())]
# por tipo: só extrema em presidente, só em governador
for nome, sel in (("só presidente", M.ext_pres & ~M.ext_gov), ("só governador", M.ext_gov & ~M.ext_pres), ("nenhuma", ~M.ext_pres & ~M.ext_gov), ("as duas", M.dois)):
    s = M[sel]
    print(f"  {nome}: n {len(s)} | aptos mudou {100 * (s.daptos != 0).mean():.1f}% | |dcomp_dev|>5: {100 * (s.abs_dcomp_dev > 5).mean():.1f}% | mediana |dcomp_dev| {s.abs_dcomp_dev.median():.2f} | mediana comp2 {s.p_t2_comp.median():.0f} | urna mudou {100 * s.urna_mudou.mean():.1f}%")
# ---- (c) sinal coerente com o voto casado
print("(c)")
for ano, g in E.groupby("ano"):
    print(f"  {ano}: coerente com o sinal da correlação de z na UF: {int(g.coerente.sum())}/{len(g)} | com o sinal da correlação de nível: {int(g.coerente_nivel.sum())}/{len(g)}")
k, n = int(E.coerente.sum()), len(E)
print(f"  total coerente com rho_z: {k}/{n} (binomial contra 1/2: p = {binomtest(k, n, 0.5).pvalue:.2e}) | com nível: {int(E.coerente_nivel.sum())}/{n}")
res["coerente_rho"] = [k, n]; res["coerente_nivel"] = [int(E.coerente_nivel.sum()), n]
print(E.groupby(["ano", "uf"]).agg(n=("coerente", "size"), coerente=("coerente", "sum"), coerente_nivel=("coerente_nivel", "sum"), rho=("rho_uf", "first"), nivel=("niv_uf", "first")).round(3).to_string())
# referência: coerência nas seções moderadamente extremas (|z|>2dp nos dois)
for ano_uf, g in M.groupby(["ano", "uf"]):
    pass
M["moder"] = (M.z_pres.abs() > 2 * M.groupby(["ano", "uf"]).z_pres.transform("std")) & (M.z_gov.abs() > 2 * M.groupby(["ano", "uf"]).z_gov.transform("std")) & ~M.dois
print("  seções com |z|>2 dp nos dois (não extremas): n %d, coerentes com rho_z %.1f%%, com nível %.1f%%" % (M.moder.sum(), 100 * M[M.moder].coerente.mean(), 100 * M[M.moder].coerente_nivel.mean()))
print("  todas as seções: coerentes com rho_z %.1f%%" % (100 * M.coerente.mean()))
res["moder"] = [int(M.moder.sum()), float(100 * M[M.moder].coerente.mean())]
# onde rho_z e nível discordam
print("  UF-pleitos em que o sinal de rho_z difere do sinal do nível:", [(int(a), u) for (a, u), g in M.groupby(["ano", "uf"]) if np.sign(g.rho_uf.iloc[0]) != np.sign(g.niv_uf.iloc[0])])
# ---- (d) repetidas entre pleitos
rep = E.groupby(["uf", "municipality", "zone", "section"]).ano.agg(["size", list])
print("(d) chaves repetidas entre pleitos:", int((rep["size"] > 1).sum()), rep[rep["size"] > 1].to_string() if (rep["size"] > 1).any() else "")
res["repetidas"] = int((rep["size"] > 1).sum())
# mesmo prédio / município
print("  municípios com mais seções:", E.groupby(["ano", "uf", "municipio"]).size().sort_values(ascending=False).head(12).to_dict())
pr = E.groupby(["ano", "uf", "municipality", "zone", "voting_place"]).size()
print("  prédios com 2+ seções extremas no mesmo pleito:", int((pr > 1).sum()), pr[pr > 1].to_dict())
res["predios_2mais"] = int((pr > 1).sum())
# ---- lista
L = E[["uf", "municipio", "municipality", "zone", "section", "voting_place", "ano", "z_pres", "z_gov", "p_t1_comp", "p_t2_comp", "p_t1_aptos", "p_t2_aptos", "dcomp_p", "dcomp_dev",
       "p_t1_A", "p_t1_B", "p_t2_A", "p_t2_B", "t1_A", "t1_B", "t2_A", "t2_B", "coerente", "coerente_nivel", "urna_mudou", "agreg_mudou", "agregadas_g1", "agregadas_g2", "tipo_urna_g2"]].copy()
L = L.rename(columns={"ano": "pleito", "p_t1_comp": "comparecimento_1t", "p_t2_comp": "comparecimento_2t", "p_t1_aptos": "aptos_1t", "p_t2_aptos": "aptos_2t", "dcomp_p": "var_comparecimento_pp",
                      "dcomp_dev": "var_comp_menos_mediana_predio_pp", "p_t1_A": "pres_A_1t", "p_t1_B": "pres_B_1t", "p_t2_A": "pres_A_2t", "p_t2_B": "pres_B_2t",
                      "t1_A": "gov_fin1_1t", "t1_B": "gov_fin2_1t", "t2_A": "gov_fin1_2t", "t2_B": "gov_fin2_2t"})
L["pleito"] = L.pleito.astype(str) + "-t2"
L = L.sort_values(["pleito", "uf", "municipality", "zone", "section"])
L.to_csv(os.path.join(T, "C6-11-A_81_secoes.csv"), sep=";", decimal=",", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250)
print(L[["uf", "municipio", "zone", "section", "pleito", "z_pres", "z_gov", "comparecimento_1t", "comparecimento_2t", "aptos_1t", "aptos_2t", "pres_A_1t", "pres_B_1t", "pres_A_2t", "pres_B_2t", "gov_fin1_1t", "gov_fin2_1t", "gov_fin1_2t", "gov_fin2_2t", "coerente"]].round(1).to_string(index=False))
json.dump(res, open(os.path.join(T, "c611b_res.json"), "w"), indent=1, default=float)
# Poisson contra as referências
r = pd.read_csv(os.path.join(T, "c611_resumo.csv"), sep=";", decimal=",", encoding="utf-8-sig")
for col in ("esp_independencia", "esp_normal_bivariada", "esp_copula_gauss", "esp_perm_residuo", "esp_vigesimo_superior"):
    print(col, "total %.1f, P(X>=81) = %.2e" % (r[col].sum(), poisson.sf(80, r[col].sum())), "| por ano:", {int(a): (int(g.nos_dois.sum()), round(g[col].sum(), 1), float("%.2g" % poisson.sf(g.nos_dois.sum() - 1, g[col].sum()))) for a, g in r.groupby("ano")})
for _, x in r.iterrows():
    if x.nos_dois >= 6:
        print("  ", int(x.ano), x.uf, int(x.nos_dois), "cópula %.1f (p %.2g) | permutação %.1f (p %.2g)" % (x.esp_copula_gauss, poisson.sf(x.nos_dois - 1, x.esp_copula_gauss), x.esp_perm_residuo, poisson.sf(x.nos_dois - 1, x.esp_perm_residuo)))
