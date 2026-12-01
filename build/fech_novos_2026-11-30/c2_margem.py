import pandas as pd
d = pd.read_csv(r"E:\voto\research\varredura_forense\bu\confere_2026-t2_RS.csv", sep=None, engine="python", encoding="utf-8-sig", nrows=3)
print(list(d.columns))
d = pd.read_csv(r"E:\voto\research\varredura_forense\bu\confere_2026-t2_RS.csv", sep=";", decimal=",", encoding="utf-8-sig", low_memory=False)
print(len(d), d["ref_v13"].sum(), d["ref_v22"].sum(), d["ref_v22"].sum() - d["ref_v13"].sum())
cz = [c for c in d.columns if c in ("municipality", "zone", "section", "ref_v13", "ref_v22", "bu_v13", "bu_v22", "status")]
m = d[(d["municipality"].astype(str).str.lstrip("0") == "89060") & (d["zone"].astype(int) == 17) & (d["section"].astype(int) == 191)]
print(m[cz].to_string())
