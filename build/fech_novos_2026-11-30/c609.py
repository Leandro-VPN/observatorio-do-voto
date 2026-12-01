import json, os
import numpy as np, pandas as pd
from comum import painel, KEY, T

rng = np.random.default_rng(12345)
V2 = ["fatia_a", "swing", "dcomp", "manual", "tardio", "enc", "cancel", "troca_no_dia"]
V1 = ["fatia_a_t1", "swing", "dcomp", "manual_t1", "tardio_t1", "enc_t1", "cancel_t1", "troca_no_dia_t1"]


def mat(d, cols, dentro=True):
    x = d[cols].astype(float)
    if dentro:
        x = x - x.groupby(d["predio"]).transform("mean")
    return x.rank().corr().to_numpy()


def frob(a, b):
    return float(np.linalg.norm(a - b))


def metades(d, cols, k=10):
    pr = d["predio"].unique(); out = []
    for _ in range(k):
        m = rng.random(len(pr)) < 0.5
        out.append(frob(mat(d[d.predio.isin(pr[m])], cols), mat(d[d.predio.isin(pr[~m])], cols)))
    return float(np.mean(out)), float(np.max(out))


P = {}
for a in (2022, 2026):
    d = painel(a)
    for c in ("troca_no_dia", "troca_no_dia_t1"):
        d[c] = d[c].astype(float)
    P[a] = d
res = {}
M2, M1, D2, D1 = {}, {}, {}, {}
for a in (2022, 2026):
    d2 = P[a].dropna(subset=V2[:-1]).copy(); d2["troca_no_dia"] = d2.troca_no_dia.fillna(0.0)
    d1 = P[a].dropna(subset=V1[:-1]).copy(); d1["troca_no_dia_t1"] = d1.troca_no_dia_t1.fillna(0.0)
    D2[a], D1[a] = d2, d1
    M2[a], M1[a] = mat(d2, V2), mat(d1, V1)
    print(a, "seções T2:", len(d2), "T1:", len(d1))
    res[f"n_{a}"] = [int(len(d2)), int(len(d1))]
    for bruto in (False,):
        pass
idx = {v: i for i, v in enumerate(V2)}
print("\n== correlações principais dentro do prédio (Spearman) ==")
for a_, b_ in (("fatia_a", "dcomp"), ("swing", "manual"), ("fatia_a", "manual"), ("fatia_a", "swing"), ("swing", "dcomp")):
    print(f"  {a_} × {b_}: 2022 {M2[2022][idx[a_], idx[b_]]:+.4f} | 2026 {M2[2026][idx[a_], idx[b_]]:+.4f}")
    res[f"within_{a_}_{b_}"] = [float(M2[2022][idx[a_], idx[b_]]), float(M2[2026][idx[a_], idx[b_]])]
mb = {a: mat(D2[a], V2, dentro=False) for a in (2022, 2026)}
print("  Frobenius 2022×2026 dentro do prédio: %.4f | bruta: %.4f" % (frob(M2[2022], M2[2026]), frob(mb[2022], mb[2026])))
res["frob_2022_2026_dentro"] = frob(M2[2022], M2[2026]); res["frob_2022_2026_bruta"] = frob(mb[2022], mb[2026])
for a in (2022, 2026):
    h = metades(D2[a], V2); print(f"  metades {a}: média {h[0]:.4f} máx {h[1]:.4f}"); res[f"metades_{a}"] = h
print("\n== (b) 1º × 2º turno do mesmo ano e 1º × 1º entre anos (dentro do prédio) ==")
for a in (2022, 2026):
    # mesmas seções nos dois turnos
    k = D2[a][KEY].merge(D1[a][KEY], on=KEY)
    s2 = D2[a].merge(k, on=KEY); s1 = D1[a].merge(k, on=KEY)
    f = frob(mat(s2, V2), mat(s1, V1))
    print(f"  {a}: T1 × T2 (8 variáveis; swing e dcomp são as mesmas nos dois): {f:.4f} | seções {len(k)}")
    res[f"frob_t1_t2_{a}"] = f
    m2_, m1_ = mat(s2, V2), mat(s1, V1)
    dif = [(V2[i], V2[j], m1_[i, j], m2_[i, j]) for i in range(8) for j in range(i + 1, 8)]
    dif.sort(key=lambda x: -abs(x[3] - x[2]))
    for x in dif[:5]:
        print(f"      {x[0]} × {x[1]}: T1 {x[2]:+.3f} → T2 {x[3]:+.3f}")
    res[f"t1_t2_top_{a}"] = [[x[0], x[1], float(x[2]), float(x[3])] for x in dif[:5]]
f = frob(M1[2022], M1[2026]); print(f"  T1 2022 × T1 2026: {f:.4f}"); res["frob_t1_2022_t1_2026"] = f
print("  T2 2022 × T2 2026: %.4f" % frob(M2[2022], M2[2026]))
# quanto da distância entre pleitos vem dos pares que mais mudam
dm = (M2[2026] - M2[2022])
pares = sorted([(V2[i], V2[j], float(M2[2022][i, j]), float(M2[2026][i, j])) for i in range(8) for j in range(i + 1, 8)], key=lambda x: -abs(x[3] - x[2]))
tot = sum((x[3] - x[2]) ** 2 for x in pares)
print("  decomposição do quadrado da distância 2022×2026 (pares únicos):")
for x in pares[:6]:
    print(f"      {x[0]} × {x[1]}: {x[2]:+.3f} → {x[3]:+.3f} | {100 * (x[3] - x[2]) ** 2 / tot:.0f}%")
res["pares_top"] = [[x[0], x[1], x[2], x[3], 100 * (x[3] - x[2]) ** 2 / tot] for x in pares[:6]]

print("\n== (a) swing × manual com controles (resíduos dentro do prédio, depois Spearman) ==")


def parcial(d, a_, b_, ctrl):
    x = d[[a_, b_]].astype(float)
    C = d[ctrl].astype(float) if ctrl else None
    g = d["predio"]
    x = x - x.groupby(g).transform("mean")
    if C is not None:
        C = C - C.groupby(g).transform("mean")
        C = C.loc[:, C.abs().sum() > 1e-9]
        Cm = C.to_numpy()
        beta, *_ = np.linalg.lstsq(Cm, x.to_numpy(), rcond=None)
        x = pd.DataFrame(x.to_numpy() - Cm @ beta, columns=[a_, b_])
    return float(x.rank().corr().iloc[0, 1])


for a in (2022, 2026):
    d = D2[a].copy()
    d = d[d.modelo_urna.notna()].copy()
    d["num_zona"] = d.groupby("zona").section.rank(pct=True)
    d["laptos"] = np.log(d.t2_aptos.clip(lower=1))
    md = pd.get_dummies(d.modelo_urna, prefix="m", dtype=float)
    md = md.loc[:, md.sum() >= 50].iloc[:, 1:]
    d = pd.concat([d.reset_index(drop=True), md.reset_index(drop=True)], axis=1)
    print(f"  {a}: modelos", dict(D2[a].modelo_urna.value_counts().head(8)))
    for par in (("swing", "manual"), ("fatia_a", "manual"), ("fatia_a", "dcomp")):
        r0 = parcial(d, *par, None); r1 = parcial(d, *par, ["posto_num"]); r2 = parcial(d, *par, list(md.columns)); r3 = parcial(d, *par, ["posto_num"] + list(md.columns))
        r4 = parcial(d, *par, ["posto_num", "num_zona", "laptos"] + list(md.columns))
        print(f"      {par[0]} × {par[1]}: sem controle {r0:+.4f} | posto {r1:+.4f} | modelo {r2:+.4f} | posto+modelo {r3:+.4f} | posto+num_zona+log aptos+modelo {r4:+.4f}")
        res[f"parcial_{a}_{par[0]}_{par[1]}"] = [r0, r1, r2, r3, r4]
    # gradientes do posto
    for v in ("swing", "manual", "fatia_a", "dcomp"):
        x = d[[v, "posto_num"]].astype(float); x = x - x.groupby(d.predio).transform("mean")
        print(f"      Spearman dentro do prédio {v} × posto_num: {x.rank().corr().iloc[0, 1]:+.4f}")
        res[f"posto_{a}_{v}"] = float(x.rank().corr().iloc[0, 1])

print("\n== (c) voto × troca, tardio, enc, cancel: dentro do prédio e bruta, nacional e por UF ==")
lin = []
for a in (2022, 2026):
    for turno, D, V in (("t2", D2[a], V2), ("t1", D1[a], V1)):
        for escopo, s in [("BR", D)] + [(uf, x) for uf, x in D.groupby("uf")]:
            if len(s) < 300:
                continue
            for dentro in (True, False):
                m = mat(s, V, dentro)
                neff = len(s) - (s.predio.nunique() if dentro else 2)
                for i in (0, 1):
                    for jn in (4, 5, 6, 7):
                        r = m[i, jn]
                        lin.append(dict(ano=a, turno=turno, escopo=escopo, comparacao="dentro" if dentro else "bruta", voto=V2[i], processo=V2[jn], spearman=r, n=len(s), z=r * np.sqrt(max(neff, 1))))
t = pd.DataFrame(lin)
t.to_csv(os.path.join(T, "c609_voto_x_processo.csv"), sep=";", decimal=",", index=False, encoding="utf-8-sig")
br = t[(t.escopo == "BR")]
print(br[br.comparacao == "dentro"].pivot_table(index=["voto", "processo"], columns=["ano", "turno"], values="spearman").round(4).to_string())
print(br[br.comparacao == "bruta"].pivot_table(index=["voto", "processo"], columns=["ano", "turno"], values="spearman").round(4).to_string())
u = t[(t.escopo != "BR") & (t.comparacao == "dentro") & (t.turno == "t2")]
print("  por UF, dentro do prédio, T2: pares testados", len(u), "| |r|>0.02:", int((u.spearman.abs() > 0.02).sum()), "| |r|>0.02 e |z|>3:", int(((u.spearman.abs() > 0.02) & (u.z.abs() > 3)).sum()),
      "| esperado |z|>3 ao acaso: %.1f" % (len(u) * 0.0027))
print(u[(u.spearman.abs() > 0.02) & (u.z.abs() > 3)].sort_values("z", key=np.abs, ascending=False).round(4).head(40).to_string(index=False))
res["c_br_dentro_max"] = float(br[(br.comparacao == "dentro") & (br.turno == "t2")].spearman.abs().max())
res["c_uf_n"] = int(len(u)); res["c_uf_gt002"] = int((u.spearman.abs() > 0.02).sum()); res["c_uf_gt002_z3"] = int(((u.spearman.abs() > 0.02) & (u.z.abs() > 3)).sum())
json.dump(res, open(os.path.join(T, "c609_res.json"), "w"), indent=1)
