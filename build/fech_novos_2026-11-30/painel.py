"""Monta, por consulta própria, um painel por ano (2022, 2026): votos (base) + carga do BU + atributos do log. Grava em %TEMP%/fech_novos."""
import duckdb, os, sys
T = os.path.join(os.environ["TEMP"], "fech_novos").replace("\\", "/")
R = "E:/voto/research"
c = duckdb.connect(); c.execute(f"SET memory_limit='3GB'; SET threads=2; SET temp_directory='{T}/duck_tmp'")
DIA = {"2022-t1": "2022-10-02", "2022-t2": "2022-10-30", "2026-t1": "2026-10-04", "2026-t2": "2026-10-25"}
DIAB = {"2022-t1": "02/10/2022", "2022-t2": "30/10/2022", "2026-t1": "04/10/2026", "2026-t2": "25/10/2026"}


def tec(pl, suf):
    lg = f"{R}/varredura_forense/logs/logs_{pl}.parquet"
    return f"""
    (WITH p0 AS (SELECT CAST(uf AS VARCHAR) uf, CAST(municipality AS BIGINT) municipality, CAST(zone AS BIGINT) zone, CAST(section AS BIGINT) section,
                       modelo_urna, contingencia, contingencia_instante, votos_dia, cat_manual, votos_apos_17h, cancelamentos, serial,
                       row_number() OVER (PARTITION BY uf, municipality, zone, section ORDER BY primeira_linha) rn,
                       count(*) OVER (PARTITION BY uf, municipality, zone, section) n_princ
                FROM read_parquet('{lg}') WHERE depth = 0 AND papel = 'secao'),
          n AS (SELECT CAST(uf AS VARCHAR) uf, CAST(municipality AS BIGINT) municipality, CAST(zone AS BIGINT) zone, CAST(section AS BIGINT) section,
                       count(*) n_logs, bool_or(contingencia) alguma_contingencia FROM read_parquet('{lg}') GROUP BY ALL)
     SELECT p0.uf, p0.municipality, p0.zone, p0.section, modelo_urna modelo_urna{suf}, serial serial{suf},
            (coalesce(contingencia, false) AND coalesce(contingencia_instante, '') LIKE '{DIAB[pl]}%') troca_no_dia{suf},
            CASE WHEN votos_dia > 0 THEN 100.0 * cat_manual / votos_dia END manual{suf},
            CASE WHEN votos_dia > 0 THEN 100.0 * votos_apos_17h / votos_dia END tardio{suf},
            CASE WHEN votos_dia > 0 THEN 100.0 * cancelamentos / votos_dia END cancel{suf},
            n_logs n_logs{suf}, alguma_contingencia alguma_contingencia{suf}, n_princ n_princ{suf}
     FROM p0 JOIN n USING (uf, municipality, zone, section) WHERE rn = 1)"""


def carga(pl, suf):
    bu = f"{R}/varredura_forense/bu/secoes_{pl}.parquet"
    return f"""
    (SELECT CAST(uf AS VARCHAR) uf, CAST(municipality AS BIGINT) municipality, CAST(zone AS BIGINT) zone, CAST(section AS BIGINT) section,
            min(data_hora_carga) carga_txt{suf}, count(*) n_bu{suf}, count(DISTINCT data_hora_carga) n_cargas_dist{suf},
            any_value(tipo_arquivo_ds) tipo_arquivo{suf}, any_value(tipo_urna_ds) tipo_urna{suf}, any_value(numero_interno_urna) num_urna{suf}
     FROM read_parquet('{bu}') WHERE erro IS NULL GROUP BY ALL)"""


for ano in (2022, 2026):
    out = f"{T}/painel_{ano}.parquet"
    if os.path.exists(out) and "-f" not in sys.argv:
        print("já existe", out); continue
    b = f"{R}/padroes_2t/base_{ano}.parquet"
    extra = "b.t2_manual, b.t1_manual,"
    q = f"""COPY (
      SELECT b.uf, b.municipality, b.zone, b.section, b.voting_place, b.t2_aptos, b.t2_comp, b.t2_A, b.t2_B, b.t1_aptos, b.t1_comp, b.t1_A, b.t1_B,
             {extra} b.t2_enc_bsb, b.t1_enc_bsb, b.t1_menores,
             x2.*EXCLUDE (uf, municipality, zone, section), x1.*EXCLUDE (uf, municipality, zone, section),
             c2.*EXCLUDE (uf, municipality, zone, section), c1.*EXCLUDE (uf, municipality, zone, section)
      FROM read_parquet('{b}') b
      LEFT JOIN {tec(f'{ano}-t2', '')} x2 USING (uf, municipality, zone, section)
      LEFT JOIN {tec(f'{ano}-t1', '_t1')} x1 USING (uf, municipality, zone, section)
      LEFT JOIN {carga(f'{ano}-t2', '')} c2 USING (uf, municipality, zone, section)
      LEFT JOIN {carga(f'{ano}-t1', '_t1')} c1 USING (uf, municipality, zone, section)
    ) TO '{out}' (FORMAT PARQUET)"""
    c.execute(q)
    print(ano, c.execute(f"SELECT count(*), count(DISTINCT (uf, municipality, zone, section)), count(carga_txt), count(modelo_urna), sum((n_princ>1)::INT), sum((n_bu>1)::INT), sum((n_cargas_dist>1)::INT) FROM read_parquet('{out}')").fetchall())
