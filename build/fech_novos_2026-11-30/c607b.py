import numpy as np, pandas as pd
from comum import painel, fe, fmt, KEY
P = {a: painel(a) for a in (2022, 2026)}
for ano, outro in ((2022, 2026), (2026, 2022)):
    d = P[ano]; d = d[d.dias_antes.between(0, 90)].copy()
    d["ordem_zona"] = d.groupby("zona").carga_ts.rank(pct=True)
    d["num_zona"] = d.groupby("zona").section.rank(pct=True)
    d["swing_outro"] = d[KEY].merge(P[outro][KEY + ["swing"]], on=KEY, how="left")["swing"].to_numpy()
    d["men"] = 100 * d.t1_menores / d.t1_aptos.where(d.t1_aptos > 0)
    print("=" * 80, ano)
    print("  corr centrada no prédio ordem_zona × num_zona: %.3f" % np.corrcoef(d.ordem_zona - d.groupby("predio").ordem_zona.transform("mean"), d.num_zona - d.groupby("predio").num_zona.transform("mean"))[0, 1])
    print("  corr bruta (na zona) ordem_zona × num_zona: %.3f" % np.corrcoef(d.ordem_zona, d.num_zona)[0, 1])
    r = fe(d.swing, d.num_zona, d.predio); print("  swing ~ num_zona:", fmt(*r, ["num_zona"]))
    r = fe(d.swing, d[["ordem_zona", "num_zona"]], d.predio); print("  swing ~ ordem_zona + num_zona:", fmt(*r, ["ordem_zona", "num_zona"]))
    r = fe(d.swing, d[["ordem_zona", "num_zona", "posto_num"]], d.predio); print("  swing ~ ordem_zona + num_zona + posto_num:", fmt(*r, ["ordem_zona", "num_zona", "posto_num"]))
    r = fe(d.swing_outro, d[["ordem_zona", "num_zona", "posto_num"]], d.predio); print(f"  placebo swing {outro} ~ ordem_zona + num_zona + posto_num:", fmt(*r, ["ordem_zona", "num_zona", "posto_num"]))
    # dias antes
    r = fe(d.swing, d.dias_antes / 10, d.predio); print("  swing ~ 10 dias a mais (prédio):", fmt(*r, ["dez_dias"]))
    # menores de 18 no eleitorado × posto (proxy parcial de idade)
    r = fe(d.men, d.posto_num, d.predio); print("  % t1_menores/aptos ~ posto_num (prédio):", fmt(*r, ["posto_num"]), "| média %.3f" % d.men.mean())
    r = fe(d.men, d.ordem_zona, d.predio); print("  % t1_menores/aptos ~ ordem_zona (prédio):", fmt(*r, ["ordem_zona"]))
    r = fe(d.swing, d[["ordem_zona", "men"]], d.predio); print("  swing ~ ordem_zona + men:", fmt(*r, ["ordem_zona", "men"]))
    # por UF: sinal do coeficiente da ordem sozinha e com controle
    lin = []
    for uf, s in d.groupby("uf"):
        if len(s) < 3000: continue
        a = fe(s.swing, s.ordem_zona, s.predio); b = fe(s.swing, s[["ordem_zona", "num_zona", "posto_num"]], s.predio)
        lin.append((uf, a[0][0], a[2][0], b[0][0], b[2][0]))
    t = pd.DataFrame(lin, columns=["uf", "so", "t_so", "ctrl", "t_ctrl"])
    print("  por UF (n>=3000): UFs %d; |t|>3 sozinha: %d; |t|>3 com controle: %d; max|t| com controle: %.1f (%s)" % (len(t), (t.t_so.abs() > 3).sum(), (t.t_ctrl.abs() > 3).sum(), t.t_ctrl.abs().max(), t.loc[t.t_ctrl.abs().idxmax(), "uf"]))
    print(t.round(3).to_string(index=False))
