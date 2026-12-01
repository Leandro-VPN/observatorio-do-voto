import duckdb, glob, os
c = duckdb.connect(); c.execute("SET memory_limit='3GB'; SET threads=2")
p = "E:/voto/research/bu/2022-t2/SP_GOVERNADOR.parquet"
print([(x[0], x[1]) for x in c.execute(f"DESCRIBE SELECT * FROM read_parquet('{p}')").fetchall()])
print(c.execute(f"SELECT * FROM read_parquet('{p}') LIMIT 2").df().T.to_string())
print(c.execute(f"SELECT count(*), count(DISTINCT (CD_MUNICIPIO, NR_ZONA, NR_SECAO)) FROM read_parquet('{p}')").fetchall())
for a in (2014, 2018, 2022):
    ufs = sorted(os.path.basename(f)[:2] for f in glob.glob(f"E:/voto/research/bu/{a}-t2/*_GOVERNADOR.parquet"))
    print(a, ufs, [u for u in ufs if not os.path.exists(f"E:/voto/research/bu/{a}-t1/{u}_GOVERNADOR.parquet")])
