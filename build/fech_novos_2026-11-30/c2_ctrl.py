import duckdb, csv, sys, io
c = duckdb.connect(); c.execute("SET memory_limit='3GB'; SET threads=2")
S = "E:/voto/research/varredura_forense/logs/secoes_2026-t2.parquet"
print(c.execute(f"SELECT status_bu, count(*) n, sum(dif_log_bu) soma FROM read_parquet('{S}') GROUP BY 1 ORDER BY 2 DESC").fetchall())
print(c.execute(f"""SELECT uf, municipality, zone, section, votos_dia, bu_comparecimento, dif_log_bu, dif_bio_bu, dif_manual_bu, dif_sem_bio_bu, ligamentos_dia, contingencia, n_logs
  FROM read_parquet('{S}') WHERE status_bu NOT IN ('IGUAL') ORDER BY 1,2,3,4""").df().to_string())
print("2+ ligamentos:", c.execute(f"SELECT count(*), sum((dif_log_bu=0)::INT) FROM read_parquet('{S}') WHERE ligamentos_dia>=2").fetchall())
print("troca de urna no dia (contingencia):", c.execute(f"SELECT count(*), sum((dif_log_bu=0)::INT) FROM read_parquet('{S}') WHERE contingencia AND contingencia_instante LIKE '25/10/2026%'").fetchall())
# catálogo de mensagens
p = "E:/voto/research/varredura_forense/logs/catalogo_mensagens_2026-t2.csv"
with open(p, encoding="utf-8-sig", errors="replace") as fh:
    head = fh.readline()
    print("catalogo cabeçalho:", head.strip()[:300])
    for l in fh:
        if "uenux.vsu" in l or "Origem da sincroniza" in l or "sincronização dos arquivos dinâmicos" in l:
            print("  ", l.strip()[:300])
