import duckdb, numpy as np, pandas as pd, json, os
T = os.path.join(os.environ["TEMP"], "fech_novos")
c = duckdb.connect(); c.execute("SET memory_limit='3GB'; SET threads=2")
B = {}
for a in (2014, 2018, 2022, 2026):
    cols = "uf, municipality, zone, section, voting_place, t2_aptos, t2_comp, t2_A, t2_B, t1_aptos, t1_comp, t1_A, t1_B"
    if a >= 2018:
        cols += ", t2_manual, t2_enc_bsb"
    d = c.execute(f"SELECT {cols} FROM read_parquet('E:/voto/research/padroes_2t/base_{a}.parquet')").df()
    v2 = (d.t2_A + d.t2_B).astype(float); v1 = (d.t1_A + d.t1_B).astype(float)
    d["fatia_a"] = 100 * d.t2_A / v2.where(v2 > 0); d["swing"] = d.fatia_a - 100 * d.t1_A / v1.where(v1 > 0)
    d["dcomp"] = 100 * (d.t2_comp / d.t2_aptos.where(d.t2_aptos > 0) - d.t1_comp / d.t1_aptos.where(d.t1_aptos > 0))
    if a >= 2018:
        d["manual_bu"] = 100 * d.t2_manual / d.t2_comp.where(d.t2_comp > 0); d["enc"] = (d.t2_enc_bsb - 1020).clip(-5, 180)
    d["predio"] = d.groupby(["uf", "municipality", "zone", "voting_place"], sort=False).ngroup()
    B[a] = d


def mat(d, cols, dentro=True):
    x = d[cols].astype(float).dropna()
    if dentro:
        x = x - x.groupby(d.loc[x.index, "predio"]).transform("mean")
    return x.rank().corr()


res = {}
V3 = ["fatia_a", "swing", "dcomp"]; V5 = V3 + ["manual_bu", "enc"]
for dentro in (True, False):
    rot = "dentro do prédio" if dentro else "bruta"
    M3 = {a: mat(B[a], V3, dentro) for a in B}
    M5 = {a: mat(B[a], V5, dentro) for a in (2018, 2022, 2026)}
    print("==", rot)
    for a in B:
        print(f"  {a}: fatia_a×swing {M3[a].loc['fatia_a','swing']:+.3f} | fatia_a×dcomp {M3[a].loc['fatia_a','dcomp']:+.3f} | swing×dcomp {M3[a].loc['swing','dcomp']:+.3f}" +
              (f" | swing×manual_bu {M5[a].loc['swing','manual_bu']:+.3f} | fatia_a×manual_bu {M5[a].loc['fatia_a','manual_bu']:+.3f} | fatia_a×enc {M5[a].loc['fatia_a','enc']:+.3f} | dcomp×manual_bu {M5[a].loc['dcomp','manual_bu']:+.3f}" if a in M5 else ""))
        res[f"{rot}_{a}"] = {k: float(v) for k, v in {"fa_sw": M3[a].loc['fatia_a', 'swing'], "fa_dc": M3[a].loc['fatia_a', 'dcomp'], "sw_dc": M3[a].loc['swing', 'dcomp']}.items()}
        if a in M5:
            res[f"{rot}_{a}"].update(sw_man=float(M5[a].loc['swing', 'manual_bu']), fa_man=float(M5[a].loc['fatia_a', 'manual_bu']))
    for x, y in ((2014, 2018), (2018, 2022), (2022, 2026)):
        s = f"  Frobenius 3 variáveis {x}×{y}: {np.linalg.norm(M3[x].to_numpy() - M3[y].to_numpy()):.4f}"
        res[f"{rot}_frob3_{x}_{y}"] = float(np.linalg.norm(M3[x].to_numpy() - M3[y].to_numpy()))
        if x in M5:
            s += f" | 5 variáveis: {np.linalg.norm(M5[x].to_numpy() - M5[y].to_numpy()):.4f}"
            res[f"{rot}_frob5_{x}_{y}"] = float(np.linalg.norm(M5[x].to_numpy() - M5[y].to_numpy()))
        print(s)
json.dump(res, open(os.path.join(T, "c609b_res.json"), "w"), indent=1)
