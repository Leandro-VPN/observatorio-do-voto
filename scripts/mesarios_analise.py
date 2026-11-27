"""Títulos de mesário repetidos entre seções: contagem a partir da extração de scripts/mesarios_titulos.py.

Verificação pós-protocolo (24/11/2026), descritiva — título repetido não indica irregularidade por si só. Trabalha só com o
identificador embaralhado do título (tid); o número não existe na extração.

  mesarios_analise.py <pleito> [<pleito> ...]
Para cada pleito grava em research/varredura_forense/mesarios/:
  resumo_<pleito>.json       contagens (cobertura, registros, repetições por alcance, intervalos, comparação com pares ao acaso)
  repetidos_<pleito>.parquet uma linha por (título repetido, seção): tid, uf, município, zona, seção, instante do 1º registro,
                             se é eleitor da seção, alcance da repetição, menor distância para outro título do mesmo log
Só contam os eventos do dia do pleito (o log de uma urna traz também o 1º turno e os testes)."""
import json
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import mesarios_titulos as M  # noqa: E402
import varredura_forense_logs as V  # noqa: E402

REG = 'Mesário # registrado'
HAB = 'Mesário # habilitou o eleitor'
# hora legal em relação a Brasília, por UF (aproximação: o oeste do AM e Fernando de Noronha ficam com a hora da UF)
FUSO = {'AC': -2, 'AM': -1, 'MT': -1, 'MS': -1, 'RO': -1, 'RR': -1}
ALCANCES = ('mesmo município e zona', 'mesmo município, outra zona', 'mesma UF, outro município', 'UFs diferentes')


def _fuso_sql():
    return 'CASE uf ' + ' '.join(f"WHEN '{u}' THEN {h}" for u, h in FUSO.items()) + ' ELSE 0 END'


def analisa(pleito, pasta=None, con=None):
    pasta = Path(pasta or M.WORK / pleito)
    partes = sorted(pasta.glob('part-*.parquet'))
    if not partes:
        raise SystemExit(f'{pleito}: sem extração em {pasta}')
    recibos = [json.loads(p.with_suffix('.json').read_text(encoding='utf-8')) for p in partes if p.with_suffix('.json').exists()]
    con = con or duckdb.connect()
    dia = V.DIA[pleito]
    glob = (pasta / 'part-*.parquet').as_posix()
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE ev AS
        SELECT DISTINCT uf, municipality, zone, section, evento, fase, tid, dv_ok, uf_titulo, dist_min_log, titulos_no_log,
               strptime(ts, '%d/%m/%Y %H:%M:%S') AS ts
        FROM read_parquet('{glob}', union_by_name=true) WHERE ts LIKE '{dia} %' AND app = 'VOTA'""")
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    um = lambda sql: q(sql)[0][0]                # noqa: E731
    r = {'pleito': pleito, 'dia': dia, 'versao': M.VERSAO, 'blocos': len(partes),
         'pacotes_lidos': sum(x['pacotes'] for x in recibos), 'pacotes_com_falha': sum(len(x['falhas']) for x in recibos),
         'aviso': 'descritivo — título repetido não indica irregularidade por si só; verificação criada depois do protocolo v1.0'}
    r['eventos_no_dia'] = dict(q('SELECT evento, count(*) FROM ev GROUP BY 1 ORDER BY 2 DESC'))
    # registro de presença: uma linha por (título, seção), com o primeiro instante
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE reg AS
        SELECT r.*, coalesce(e.eleitor, false) AS eleitor_da_secao FROM (
            SELECT *, ts - to_hours({_fuso_sql()}) AS ts_brasilia FROM (
                SELECT tid, uf, municipality, zone, section, min(ts) AS ts, count(*) AS n_registros, any_value(dv_ok) AS dv_ok,
                       any_value(uf_titulo) AS uf_titulo, min(dist_min_log) AS dist_min_log, arg_min(fase, ts) AS fase
                FROM ev WHERE evento = '{REG}' GROUP BY tid, uf, municipality, zone, section)) r
        LEFT JOIN (SELECT DISTINCT tid, uf, municipality, zone, section, true AS eleitor
                   FROM ev WHERE evento = 'Mesário # é eleitor da seção') e USING (tid, uf, municipality, zone, section)""")
    r['secoes_com_registro'] = um('SELECT count(*) FROM (SELECT DISTINCT uf, municipality, zone, section FROM reg)')
    r['registros_titulo_secao'] = um('SELECT count(*) FROM reg')
    r['titulos_distintos'] = um('SELECT count(DISTINCT tid) FROM reg')
    r['registros_com_dv_invalido'] = um('SELECT count(*) FROM reg WHERE NOT dv_ok')
    r['mesarios_por_secao'] = dict(q('SELECT n, count(*) FROM (SELECT count(*) n FROM reg GROUP BY uf, municipality, zone, section) '
                                     'GROUP BY 1 ORDER BY 1'))
    r['registros_por_fase'] = {str(k): v for k, v in q('SELECT fase, count(*) FROM reg GROUP BY 1 ORDER BY 2 DESC')}
    r['registros_de_eleitor_da_secao'] = um('SELECT count(*) FROM reg WHERE eleitor_da_secao')
    # títulos em mais de uma seção
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE rep AS
        SELECT reg.*, t.n_secoes, t.alcance, t.secoes_como_eleitor FROM reg JOIN (
            SELECT tid, count(*) AS n_secoes, sum(eleitor_da_secao::INT) AS secoes_como_eleitor,
                   CASE WHEN count(DISTINCT uf) > 1 THEN '{ALCANCES[3]}'
                        WHEN count(DISTINCT municipality) > 1 THEN '{ALCANCES[2]}'
                        WHEN count(DISTINCT zone) > 1 THEN '{ALCANCES[1]}' ELSE '{ALCANCES[0]}' END AS alcance
            FROM reg GROUP BY tid HAVING count(*) > 1) t USING (tid)""")
    # menor intervalo entre dois registros do mesmo título em seções diferentes, contando TODOS os registros do dia (o mesário
    # é registrado de novo no encerramento; só o primeiro registro de cada seção esconderia pares como 17:02 x 17:03)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE iv AS
        WITH e AS (SELECT tid, uf, municipality, zone, section, epoch(ts - to_hours({_fuso_sql()})) AS s
                   FROM ev SEMI JOIN (SELECT DISTINCT tid FROM rep) USING (tid) WHERE evento = '{REG}')
        SELECT a.tid, min(abs(a.s - b.s)) AS intervalo_min_s FROM e a JOIN e b
          ON a.tid = b.tid AND (a.uf, a.municipality, a.zone, a.section) < (b.uf, b.municipality, b.zone, b.section) GROUP BY a.tid""")
    con.execute('CREATE OR REPLACE TEMP TABLE rep AS SELECT rep.*, iv.intervalo_min_s FROM rep JOIN iv USING (tid)')
    r['titulos_em_mais_de_uma_secao'] = um('SELECT count(DISTINCT tid) FROM rep')
    r['registros_envolvidos'] = um('SELECT count(*) FROM rep')
    r['por_alcance'] = {a: 0 for a in ALCANCES} | dict(q('SELECT alcance, count(DISTINCT tid) FROM rep GROUP BY 1'))
    r['por_numero_de_secoes'] = dict(q('SELECT n_secoes, count(DISTINCT tid) FROM rep GROUP BY 1 ORDER BY 1'))
    r['repetidos_por_100_mil_titulos'] = round(1e5 * r['titulos_em_mais_de_uma_secao'] / max(r['titulos_distintos'], 1), 2)
    r['repetidos_secoes_como_eleitor'] = dict(q('SELECT secoes_como_eleitor, count(DISTINCT tid) FROM rep GROUP BY 1 ORDER BY 1'))
    r['repetidos_com_titulo_parecido_no_mesmo_log'] = {
        f'distancia<={d}': um(f'SELECT count(DISTINCT tid) FROM rep WHERE dist_min_log <= {d}') for d in (2, 3, 4)}
    fora = f"alcance IN ('{ALCANCES[2]}', '{ALCANCES[3]}')"
    r['intervalo_entre_registros_outro_municipio_s'] = dict(zip(
        ('n', 'min', 'p10', 'mediana', 'p90', 'ate_60s', 'ate_600s'),
        q(f"""SELECT count(*), min(i), quantile_cont(i, 0.1), median(i), quantile_cont(i, 0.9), count(*) FILTER (i <= 60),
                     count(*) FILTER (i <= 600) FROM (SELECT DISTINCT tid, intervalo_min_s i FROM rep WHERE {fora})""")[0]))
    # referência: intervalo entre dois registros quaisquer de seções diferentes, tirados ao acaso (os registros se
    # concentram antes da abertura; por isso intervalos curtos entre cidades são esperados mesmo sem relação entre elas)
    r['intervalo_entre_pares_ao_acaso_s'] = dict(zip(
        ('n', 'p10', 'mediana', 'p90', 'ate_60s', 'ate_600s'),
        q("""WITH a AS (SELECT epoch(ts_brasilia) e, row_number() OVER () k FROM (SELECT * FROM reg USING SAMPLE reservoir(200000 ROWS) REPEATABLE (1))),
                  b AS (SELECT epoch(ts_brasilia) e, row_number() OVER () k FROM (SELECT * FROM reg USING SAMPLE reservoir(200000 ROWS) REPEATABLE (2)))
             SELECT count(*), quantile_cont(abs(a.e - b.e), 0.1), median(abs(a.e - b.e)), quantile_cont(abs(a.e - b.e), 0.9),
                    count(*) FILTER (abs(a.e - b.e) <= 60), count(*) FILTER (abs(a.e - b.e) <= 600) FROM a JOIN b USING (k)""")[0]))
    # mesma régua dos casos: par ao acaso de (título, seção) de municípios diferentes, menor intervalo entre TODOS os
    # registros do dia de um e do outro (abertura e encerramento) — o encerramento é às 17h em todo lugar, o que aproxima
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE regs AS
        SELECT tid, uf, municipality, zone, section, list(epoch(ts - to_hours({_fuso_sql()}))) AS ss
        FROM ev WHERE evento = '{REG}' GROUP BY tid, uf, municipality, zone, section""")
    r['intervalo_entre_pares_ao_acaso_todos_os_registros_s'] = dict(zip(
        ('n', 'p10', 'mediana', 'p90', 'ate_60s', 'ate_600s'),
        q("""WITH a AS (SELECT *, row_number() OVER () k FROM (SELECT * FROM regs USING SAMPLE reservoir(200000 ROWS) REPEATABLE (3))),
                  b AS (SELECT *, row_number() OVER () k FROM (SELECT * FROM regs USING SAMPLE reservoir(200000 ROWS) REPEATABLE (4))),
                  d AS (SELECT list_min(flatten(list_transform(a.ss, lambda x: list_transform(b.ss, lambda y: abs(x - y))))) i
                        FROM a JOIN b USING (k) WHERE (a.uf, a.municipality) <> (b.uf, b.municipality))
             SELECT count(*), quantile_cont(i, 0.1), median(i), quantile_cont(i, 0.9), count(*) FILTER (i <= 60),
                    count(*) FILTER (i <= 600) FROM d""")[0]))
    r['registros_por_hora_brasilia'] =dict(q("SELECT strftime(ts_brasilia, '%H'), count(*) FROM reg GROUP BY 1 ORDER BY 1"))
    # habilitação manual: mesário que liberou eleitor numa seção onde não tem registro no dia
    r['habilitacoes_manuais'] = um(f"SELECT count(*) FROM ev WHERE evento = '{HAB}'")
    r['habilitacoes_por_titulo_sem_registro_na_secao'] = um(f"""
        SELECT count(*) FROM ev e ANTI JOIN reg USING (tid, uf, municipality, zone, section) WHERE e.evento = '{HAB}'""")
    r['titulos_que_habilitaram_em_mais_de_uma_secao'] = um(f"""
        SELECT count(*) FROM (SELECT tid FROM ev WHERE evento = '{HAB}' GROUP BY tid
                              HAVING count(DISTINCT (uf, municipality, zone, section)) > 1)""")
    saida = M.WORK / f'repetidos_{pleito}.parquet'
    con.execute(f"""COPY (SELECT tid, n_secoes, alcance, intervalo_min_s, secoes_como_eleitor, uf, municipality, zone, section, ts,
                                 ts_brasilia, eleitor_da_secao, n_registros, uf_titulo, dist_min_log, fase
                          FROM rep ORDER BY n_secoes DESC, tid, ts_brasilia) TO '{saida.as_posix()}' (FORMAT parquet)""")
    (M.WORK / f'resumo_{pleito}.json').write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
    return r


def main():
    for pleito in sys.argv[1:] or ['2026-t2']:
        r = analisa(pleito)
        print(json.dumps({k: v for k, v in r.items() if k not in ('eventos_no_dia', 'mesarios_por_secao')},
                         ensure_ascii=False, indent=1, default=str), flush=True)


if __name__ == '__main__':
    main()
