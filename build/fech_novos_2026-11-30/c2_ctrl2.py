import duckdb
c = duckdb.connect(); c.execute("SET memory_limit='3GB'; SET threads=2")
L = "E:/voto/research/varredura_forense/logs/logs_2026-t2.parquet"
S = "E:/voto/research/varredura_forense/logs/secoes_2026-t2.parquet"
print(c.execute(f"""WITH l AS (SELECT uf, municipality, zone, section, serial, depth, votos_dia, ligamentos_dia, ultima_linha, erros_votacao_top
     FROM read_parquet('{L}') WHERE erros_votacao_top LIKE '%uenux.vsu%')
  SELECT l.*, s.votos_dia votos_secao, s.bu_comparecimento, s.dif_log_bu, s.status_bu, s.n_logs FROM l LEFT JOIN read_parquet('{S}') s USING (uf, municipality, zone, section)""").df().to_string())
for pl in ["2026-t1", "2022-t2", "2022-t1", "2024-t1"]:
    try:
        print(pl, c.execute(f"""SELECT count(*) FROM read_parquet('E:/voto/research/varredura_forense/logs/logs_{pl}.parquet') WHERE erros_votacao_top LIKE '%uenux.vsu%'""").fetchall())
    except Exception as e:
        print(pl, "erro", str(e)[:100])
