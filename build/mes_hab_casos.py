"""Detalhe dos pares entre municípios com habilitação nos dois lados (sem título nem tid na saída)."""
import sys

import duckdb

sys.path[:0] = ['src', 'scripts']
import mesarios_analise as A  # noqa: E402
import varredura_forense_logs as V  # noqa: E402

CASOS = {'2026-t1': [('SP', 189, 123, 'SP', 295, 207, 'Itanhaém × Peruíbe'), ('SP', 25, 101, 'SP', 217, 261, 'Birigui × Mauá'),
                     ('TO', 29, 492, 'TO', 3, 130, 'Palmas × Porto Nacional')],
         '2026-t2': [('PR', 9, 170, 'PR', 10, 294, 'Campo Largo × Lapa')]}
con = duckdb.connect()
con.execute('SET enable_progress_bar = false')
for pleito, casos in CASOS.items():
    g = f'research/varredura_forense/mesarios/{pleito}/part-*.parquet'
    for u1, z1, s1, u2, z2, s2, nome in casos:
        con.execute(f"""CREATE OR REPLACE TEMP TABLE e AS
            SELECT DISTINCT uf, zone, section, depth, evento, fase, tid, dist_min_log, pontos, strptime(ts, '%d/%m/%Y %H:%M:%S') ts
            FROM read_parquet('{g}', union_by_name=true)
            WHERE ts LIKE '{V.DIA[pleito]} %' AND app = 'VOTA' AND ((uf, zone, section) = ('{u1}', {z1}, {s1}) OR (uf, zone, section) = ('{u2}', {z2}, {s2}))""")
        comum = con.execute(f"""SELECT tid FROM e WHERE evento = '{A.REG}' GROUP BY tid HAVING count(DISTINCT (uf, zone, section)) > 1""").fetchall()
        print(f'\n=== {pleito} {nome}: títulos em comum {len(comum)}')
        for (uf, z, s) in ((u1, z1, s1), (u2, z2, s2)):
            print(f'  -- {uf} z{z} s{s}')
            rows = con.execute(f"""
                SELECT tid IN ({','.join(repr(c[0]) for c in comum)}) AS comum,
                       list(strftime(ts, '%H:%M:%S') || ' ' || coalesce(fase, '?') ORDER BY ts) FILTER (evento = '{A.REG}') AS registros,
                       count(*) FILTER (evento = '{A.HAB}') AS habs,
                       strftime(min(ts) FILTER (evento = '{A.HAB}'), '%H:%M:%S') AS hab0, strftime(max(ts) FILTER (evento = '{A.HAB}'), '%H:%M:%S') AS hab1,
                       count(*) FILTER (evento = 'Mesário # é eleitor da seção') AS e_eleitor,
                       count(*) FILTER (evento = 'Mesário # não é eleitor da seção') AS nao_eleitor,
                       count(*) FILTER (evento = 'Biometria do mesário # encontrada em eleitores' OR evento = 'Biometria do mesário # encontrada em eleitores (#)') AS bio_eleitores,
                       count(*) FILTER (evento = 'Biometria do mesário # encontrada nos arquivos coletados (#)') AS bio_coletados,
                       count(*) FILTER (evento = 'Mesário # já registrado') AS ja_registrado,
                       min(dist_min_log) AS dist_min, min(depth) AS depth
                FROM e WHERE (uf, zone, section) = ('{uf}', {z}, {s}) GROUP BY tid ORDER BY min(ts)""").fetchall()
            for i, r in enumerate(rows):
                print(f"     {'COMUM' if r[0] else f'outro{i}'}: registros {r[1]} | habs {r[2]} ({r[3]}–{r[4]}) | é eleitor {r[5]} / não é {r[6]} | "
                      f"bio em eleitores {r[7]} / em coletados {r[8]} | já registrado {r[9]} | dist mín no log {r[10]} | depth {r[11]}")
