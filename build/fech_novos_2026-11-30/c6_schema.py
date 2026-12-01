import duckdb, pandas as pd
c = duckdb.connect(); c.execute("SET memory_limit='3GB'; SET threads=2")
for a in (2014, 2018, 2022, 2026):
    p = f"E:/voto/research/padroes_2t/base_{a}.parquet"
    print(a, c.execute(f"SELECT count(*) FROM read_parquet('{p}')").fetchone(), [(x[0], x[1]) for x in c.execute(f"DESCRIBE SELECT * FROM read_parquet('{p}')").fetchall()])
print(c.execute("SELECT * FROM read_parquet('E:/voto/research/padroes_2t/base_2026.parquet') LIMIT 3").df().T.to_string())
import glob
print(glob.glob("E:/voto/research/bu/*/*GOVERNADOR*"))
O = "E:/voto/relatorios/verificacoes/varredura_forense/C6/"
for f in ["C6-07_calendario_resumo.csv", "C6-09_distancia_entre_matrizes.csv", "C6-11_presidente_x_governador.csv"]:
    print(f); print(pd.read_csv(O + f, sep=";", decimal=",", encoding="utf-8-sig").to_string())
t = pd.read_csv(O + "C6-07_calendario_da_carga.csv", sep=";", decimal=",", encoding="utf-8-sig")
print(t[t.termo.str.startswith("ordem") & t.desfecho.isin(["swing", "fatia_a", "manual"])].to_string())
t = pd.read_csv(O + "C6-06_numero_da_secao.csv", sep=";", decimal=",", encoding="utf-8-sig")
print(t[t.termo.str.startswith("posto")].to_string())
print(pd.read_csv(O + "C6-09_correlacoes_2022_x_2026.csv", sep=";", decimal=",", encoding="utf-8-sig").to_string())
