import duckdb, json, sys
c = duckdb.connect()
c.execute("SET memory_limit='3GB'; SET threads=2")
R = "E:/voto/research/varredura_forense"
W = "uf='RS' AND CAST(municipality AS VARCHAR) LIKE '%89060' AND CAST(zone AS INTEGER)=17 AND CAST(section AS INTEGER)=191"
for nome in ["bu/secoes_2026-t2.parquet", "logs/logs_2026-t2.parquet", "logs/secoes_2026-t2.parquet", "bu/secoes_2026-t1.parquet", "logs/secoes_2026-t1.parquet"]:
    p = f"{R}/{nome}"
    cols = c.execute(f"DESCRIBE SELECT * FROM read_parquet('{p}')").fetchall()
    print("=" * 30, nome, len(cols), "colunas")
    if "-v" in sys.argv:
        print([(x[0], x[1]) for x in cols])
    rows = c.execute(f"SELECT * FROM read_parquet('{p}') WHERE {W}").df()
    for i, r in rows.iterrows():
        print("--- linha", i)
        for k, v in r.items():
            s = str(v)
            if "titulo" in k.lower() or "eleitor_id" in k.lower():
                s = "<omitido>"
            print(f"  {k}: {s[:400]}")
