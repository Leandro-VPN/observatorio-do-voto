import json, os
import numpy as np, pandas as pd
from comum import painel, fe, fmt, KEY, T

P = {a: painel(a) for a in (2022, 2026)}
res = {}
for ano, outro in ((2022, 2026), (2026, 2022)):
    d = P[ano]
    print("=" * 100); print(ano, "seções", len(d), "com carga", d.carga_ts.notna().sum())
    d = d[d.dias_antes.between(0, 90)].copy()
    print("  dias_antes 0..90:", len(d), "| fora:", int((~P[ano].dias_antes.between(0, 90)).sum()), "| mediana", d.dias_antes.median(), "| carga no dia", int((d.dias_antes == 0).sum()))
    d["ordem_zona"] = d.groupby("zona").carga_ts.rank(pct=True)
    o = d[KEY].merge(P[outro][KEY + ["swing", "fatia_a"]], on=KEY, how="left")
    d["swing_outro"] = o["swing"].to_numpy()
    # 1) número principal e placebo
    r = fe(d.swing, d.ordem_zona, d.predio); print("  [principal] swing ~ ordem_zona | prédio:", fmt(*r, ["ordem_zona"]))
    res[f"{ano}_proprio"] = [float(r[0][0]), float(r[2][0]), r[3]]
    r = fe(d.swing_outro, d.ordem_zona, d.predio); print(f"  [placebo]  swing de {outro} ~ ordem_zona de {ano} | prédio:", fmt(*r, ["ordem_zona"]))
    res[f"{ano}_placebo"] = [float(r[0][0]), float(r[2][0]), r[3]]
    # empates no carimbo (resolução de minuto)
    d["n_mesmo_min_zona"] = d.groupby(["zona", "carga_ts"]).section.transform("size")
    print("  seções que dividem o minuto de carga com outra da zona: %.1f%%; segundos != 00: %d" % (100 * (d.n_mesmo_min_zona > 1).mean(), int((d.carga_ts.dt.second != 0).sum())))
    # (a) correlação dentro do prédio entre ordem de carga e número da seção
    m = d[d.groupby("predio").section.transform("size") >= 3].copy()
    m["pc"] = m.groupby("predio").carga_ts.rank(pct=True)      # posto da carga no prédio
    m["pn"] = m.groupby("predio").section.rank(pct=True)       # posto do número no prédio
    m["rz"] = m.ordem_zona
    def dem(s): return s - s.groupby(m.predio).transform("mean")
    print("  (a) prédios com 3+ seções:", m.predio.nunique(), "seções", len(m))
    print("      correlação dentro do prédio (centrada) ordem_zona × posto do número: %.3f ; posto da carga no prédio × posto do número: %.3f" % (
        np.corrcoef(dem(m.rz), dem(m.pn))[0, 1], np.corrcoef(dem(m.pc), dem(m.pn))[0, 1]))
    # por prédio: Spearman carga × número
    def rho(g):
        if g.pc.nunique() < 2:
            return np.nan
        return np.corrcoef(g.pc, g.pn)[0, 1]
    rp = m.groupby("predio")[["pc", "pn"]].apply(rho).rename("rho")
    nn = m.groupby("predio").size().rename("n")
    rr = pd.concat([rp, nn], axis=1)
    print("      Spearman por prédio: mediana %.3f; p10 %.3f; p25 %.3f; média %.3f; sem variação de carga %d prédios; rho>=0.9: %.1f%%; rho>=0.5: %.1f%%; |rho|<0.3: %.1f%%; rho<=-0.3: %.1f%%; rho<=-0.9: %.1f%%" % (
        rr.rho.median(), rr.rho.quantile(.1), rr.rho.quantile(.25), rr.rho.mean(), int(rr.rho.isna().sum()), 100 * (rr.rho >= .9).mean(), 100 * (rr.rho >= .5).mean(),
        100 * (rr.rho.abs() < .3).mean(), 100 * (rr.rho <= -.3).mean(), 100 * (rr.rho <= -.9).mean()))
    m = m.merge(rr, left_on="predio", right_index=True)
    # (b) controle pelo posto do número
    r = fe(m.swing, m.ordem_zona, m.predio); print("  (b) 3+ seções: swing ~ ordem_zona:", fmt(*r, ["ordem_zona"]))
    res[f"{ano}_b_sem"] = [float(r[0][0]), float(r[2][0]), r[3]]
    r = fe(m.swing, m[["ordem_zona", "pn"]], m.predio); print("      swing ~ ordem_zona + posto_num:", fmt(*r, ["ordem_zona", "posto_num"]))
    res[f"{ano}_b_com"] = [float(r[0][0]), float(r[2][0]), float(r[0][1]), float(r[2][1]), r[3]]
    r = fe(m.swing, m.pn, m.predio); print("      swing ~ posto_num:", fmt(*r, ["posto_num"]))
    res[f"{ano}_posto"] = [float(r[0][0]), float(r[2][0]), r[3]]
    r = fe(m.swing, m.pc, m.predio); print("      swing ~ posto_carga_predio:", fmt(*r, ["posto_carga"]))
    r = fe(m.swing, m[["pc", "pn"]], m.predio); print("      swing ~ posto_carga_predio + posto_num:", fmt(*r, ["posto_carga", "posto_num"]))
    res[f"{ano}_b_pc_pn"] = [float(r[0][0]), float(r[2][0]), float(r[0][1]), float(r[2][1]), r[3]]
    # controle mais flexível: número da seção linear + posto + log
    m["secn"] = m.section.astype(float); m["lsec"] = np.log(m.secn)
    r = fe(m.swing, m[["ordem_zona", "pn", "lsec"]], m.predio); print("      swing ~ ordem_zona + posto_num + log(número):", fmt(*r, ["ordem_zona", "posto_num", "log_num"]))
    res[f"{ano}_b_flex"] = [float(r[0][0]), float(r[2][0]), r[3]]
    # placebo com controle
    r = fe(m.swing_outro, m[["ordem_zona", "pn"]], m.predio); print(f"      placebo swing de {outro} ~ ordem_zona + posto_num:", fmt(*r, ["ordem_zona", "posto_num"]))
    # (c) estratos pela correlação carga × número no prédio
    print("  (c) por estrato de Spearman(carga, número) do prédio — coeficientes separados (cada um sozinho) e conjuntos, posto dentro do prédio:")
    for lo, hi, rot in ((0.9, 1.01, "rho>=0.9"), (0.5, 0.9, "0.5<=rho<0.9"), (-0.3, 0.5, "-0.3<rho<0.5"), (-1.01, -0.3, "rho<=-0.3"), (-1.01, -0.9, "rho<=-0.9")):
        s = m[(m.rho >= lo) & (m.rho < hi)] if hi < 1 else m[m.rho >= lo]
        if rot.startswith("rho<="):
            s = m[m.rho <= hi]
        if len(s) < 500:
            print(f"      {rot}: poucas seções ({len(s)})"); continue
        r1 = fe(s.swing, s.pc, s.predio); r2 = fe(s.swing, s.pn, s.predio); r3 = fe(s.swing, s[["pc", "pn"]], s.predio)
        r4 = fe(s.swing, s.ordem_zona, s.predio)
        print(f"      {rot}: prédios {s.predio.nunique()}, seções {len(s)} | carga só: {r1[0][0]:+.3f} (t {r1[2][0]:+.1f}) | número só: {r2[0][0]:+.3f} (t {r2[2][0]:+.1f}) | juntos: carga {r3[0][0]:+.3f} (t {r3[2][0]:+.1f}), número {r3[0][1]:+.3f} (t {r3[2][1]:+.1f}) | ordem_zona só: {r4[0][0]:+.3f} (t {r4[2][0]:+.1f})")
        res[f"{ano}_c_{rot}"] = dict(predios=int(s.predio.nunique()), secoes=int(len(s)), carga_so=[float(r1[0][0]), float(r1[2][0])], numero_so=[float(r2[0][0]), float(r2[2][0])],
                                     juntos_carga=[float(r3[0][0]), float(r3[2][0])], juntos_numero=[float(r3[0][1]), float(r3[2][1])], ordem_zona_so=[float(r4[0][0]), float(r4[2][0])])
    res[f"{ano}_a"] = dict(predios=int(m.predio.nunique()), secoes=int(len(m)), corr_centrada_ordemzona_posto=float(np.corrcoef(dem(m.rz), dem(m.pn))[0, 1]),
                           corr_centrada_postocarga_posto=float(np.corrcoef(dem(m.pc), dem(m.pn))[0, 1]), rho_mediana=float(rr.rho.median()), rho_p10=float(rr.rho.quantile(.1)),
                           pct_rho_ge_09=float(100 * (rr.rho >= .9).mean()), pct_rho_le_m03=float(100 * (rr.rho <= -.3).mean()), pct_abs_lt_03=float(100 * (rr.rho.abs() < .3).mean()),
                           predios_sem_variacao=int(rr.rho.isna().sum()))
json.dump(res, open(os.path.join(T, "c607_res.json"), "w"), indent=1)
