import duckdb
c = duckdb.connect(); c.execute("SET memory_limit='3GB'; SET threads=2")
for pl in ["2026-t1", "2022-t2", "2022-t1", "2024-t1"]:
    L = f"E:/voto/research/varredura_forense/logs/logs_{pl}.parquet"
    S = f"E:/voto/research/varredura_forense/logs/secoes_{pl}.parquet"
    d = c.execute(f"""WITH l AS (SELECT DISTINCT uf, municipality, zone, section FROM read_parquet('{L}') WHERE erros_votacao_top LIKE '%uenux.vsu%')
      SELECT l.uf, l.municipality, l.zone, l.section, s.votos_dia, s.bu_comparecimento, s.dif_log_bu, s.status_bu, s.n_logs, s.ligamentos_dia, s.contingencia
      FROM l LEFT JOIN read_parquet('{S}') s USING (uf, municipality, zone, section)""").df()
    print(pl); print(d.to_string())
