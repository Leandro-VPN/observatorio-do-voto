import os, duckdb
import numpy as np, pandas as pd
T = os.path.join(os.environ["TEMP"], "fech_novos")
c = duckdb.connect(); c.execute("SET memory_limit='3GB'; SET threads=2")
L = pd.read_csv(os.path.join(T, "C6-11-A_81_secoes.csv"), sep=";", decimal=",", encoding="utf-8-sig")
L["ano"] = L.pleito.str[:4].astype(int)
tot = 0.0
for ano in (2014, 2018, 2022):
    b = c.execute(f"SELECT uf, municipality, zone, section, voting_place, t2_A, t2_B, t1_A, t1_B FROM read_parquet('E:/voto/research/padroes_2t/base_{ano}.parquet')").df()
    print(ano, "margem nacional 2T (|A−B|):", int(abs(b.t2_A.sum() - b.t2_B.sum())), "A", int(b.t2_A.sum()), "B", int(b.t2_B.sum()), "| por UF das extremas:",
          {u: int(abs(g.t2_A.sum() - g.t2_B.sum())) for u, g in b[b.uf.isin(L[L.ano == ano].uf.unique())].groupby("uf")})
    b["g"] = b.groupby(["uf", "municipality", "zone", "voting_place"], sort=False).ngroup()
    v2, v1 = b.t2_A + b.t2_B, b.t1_A + b.t1_B
    ok = (v2 > 0) & (v1 > 0)
    S = lambda x: x.where(ok, 0).groupby(b.g).transform("sum")
    loo2 = (S(b.t2_A) - b.t2_A) / (S(v2) - v2); loo1 = (S(b.t1_A) - b.t1_A) / (S(v1) - v1)
    q = (b.t1_A / v1 + loo2 - loo1).clip(0.01, 0.99)
    b["dif_votos"] = b.t2_A - v2 * q
    m = L[L.ano == ano].merge(b[["uf", "municipality", "zone", "section", "dif_votos"]], on=["uf", "municipality", "zone", "section"])
    print("   seções", len(m), "| soma de |votos de A observados − previstos| (presidente): %.0f | soma com sinal: %+.0f | mediana do módulo %.0f" % (m.dif_votos.abs().sum(), m.dif_votos.sum(), m.dif_votos.abs().median()))
    tot += m.dif_votos.abs().sum()
print("total |dif| presidente nas 81: %.0f" % tot)
# 2022: troca de urna e contingência nas 28
p = pd.read_parquet(os.path.join(T, "painel_2022.parquet"), columns=["uf", "municipality", "zone", "section", "troca_no_dia", "alguma_contingencia", "n_logs", "modelo_urna", "troca_no_dia_t1", "modelo_urna_t1", "serial", "serial_t1", "t1_aptos", "t2_aptos"])
m = L[L.ano == 2022].merge(p, on=["uf", "municipality", "zone", "section"], how="left")
print("2022, 28 seções: troca no dia 2T", int(m.troca_no_dia.fillna(False).sum()), "| alguma contingência no pacote 2T", int(m.alguma_contingencia.fillna(False).sum()), "| troca no dia 1T", int(m.troca_no_dia_t1.fillna(False).sum()),
      "| série do log diferente entre turnos", int((m.serial != m.serial_t1).sum()), "| modelos 2T", m.modelo_urna.value_counts().to_dict(), "| aptos mudou", int((m.t1_aptos != m.t2_aptos).sum()))
print("   demais 2022: troca no dia %.2f%% | contingência %.2f%% | série diferente %.2f%%" % (100 * p.troca_no_dia.fillna(False).mean(), 100 * p.alguma_contingencia.fillna(False).mean(), 100 * (p.serial != p.serial_t1).mean()))
print(L.groupby("ano")[["comparecimento_1t", "comparecimento_2t"]].sum().to_string(), L[["comparecimento_1t", "comparecimento_2t"]].sum().to_dict())
