"""Títulos de mesário repetidos entre seções: confronto com o levantamento externo divulgado em 23/11/2026.

O levantamento (Arvor Intelligence, "Um mesmo número de título em seções diferentes", lido em 30/11/2026 em
brasil.arvor.co/auditoria-2026/mesarios/relatorio.html) conta 7.092 números repetidos no 1º turno e 4.774 no 2º
(11.866 somando os turnos; 11.585 números distintos). Este script refaz a contagem na extração local
(scripts/mesarios_titulos.py) com os critérios do levantamento e acrescenta o que ele não traz:

  - a mesma contagem sob três critérios (o nosso, só Brasil, só Brasil e só o log principal do pacote);
  - alcance pelo local de votação (mesmo local, outro local do município, outro município, outra UF);
  - números repetidos nos dois turnos e se é nas mesmas seções;
  - habilitações de eleitor pelo mesmo número nas duas seções de municípios diferentes;
  - resultado e processo das seções com número repetido contra as outras seções do mesmo prédio.

Verificação pós-protocolo, descritiva — título repetido não indica irregularidade por si só. Trabalha só com o
identificador embaralhado do título (tid); nenhuma saída traz o tid nem o número.

  mesarios_levantamento.py            -> relatorios/verificacoes/varredura_forense/POS/PP-MES-02_*.csv e PP-MES-02.json"""
import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import mesarios_analise as A  # noqa: E402
import mesarios_titulos as M  # noqa: E402
import varredura_forense_logs as V  # noqa: E402

OUT = ROOT / 'relatorios' / 'verificacoes' / 'varredura_forense' / 'POS'
BASES = ROOT / 'research' / 'padroes_2t'
REG, HAB = A.REG, A.HAB
EL = 'Mesário # é eleitor da seção'
# habilitação em que a digital bateu com a biometria do cadastro de eleitores da seção (só existe para quem é eleitor dela);
# nas demais a digital é comparada com a que foi colhida na própria urna no registro do mesário ("arquivos coletados")
BE = 'Biometria do mesário # encontrada em eleitores'
PLEITOS = {'2022-t2': (2022, 't2'), '2026-t1': (2026, 't1'), '2026-t2': (2026, 't2')}
CRITERIOS = {'todas as seções e todos os logs do pacote (o da varredura)': 'true',
             'só Brasil': "uf <> 'ZZ'",
             'só Brasil e só o log principal do pacote': "uf <> 'ZZ' AND depth = 0"}
COMPARAVEL = 'só Brasil e só o log principal do pacote'
ALCANCES = ('seções do mesmo local', 'locais distintos do mesmo município', 'municípios distintos na mesma UF', 'UFs distintas')
N_PERM = 2000
# números publicados pelo levantamento externo (para a coluna de comparação; não são entrada de nenhuma conta)
EXTERNO = {
    'fonte': 'Arvor Intelligence, relatório de 23/11/2026 (brasil.arvor.co/auditoria-2026/mesarios/relatorio.html), lido em 30/11/2026',
    '2026-t1': {'repetidos': 7092, 'secoes_com_repetido': 10713, 'votos_nas_secoes': 2791092, 'pares_4_ou_mais': 230,
                'alcance': dict(zip(ALCANCES, (6727, 342, 20, 3))),
                'repeticoes': {1: 6957, 2: 120, 3: 10, 4: 2, 6: 1, 7: 1, 9: 1},
                'quatro_titulos': {'secoes': 434663, 0: 430504, 1: 4008, 2: 99, 3: 18, 4: 34}},
    '2026-t2': {'repetidos': 4774, 'secoes_com_repetido': 6035, 'votos_nas_secoes': 1602448, 'pares_4_ou_mais': 264,
                'alcance': dict(zip(ALCANCES, (4441, 313, 16, 4))),
                'repeticoes': {1: 4668, 2: 87, 3: 17, 4: 2},
                'quatro_titulos': {'secoes': 438133, 0: 436191, 1: 1848, 2: 43, 3: 10, 4: 41}},
    'dois_turnos': {'distintos': 11585, 'nos_dois_turnos': 281, 'pares_intermunicipais': 43, 'interestaduais': 7},
}
SEC = 'uf, municipality, zone, section'


def carrega_eventos(con, pleito, pasta=None):
    """Tabela ev: registros de presença e habilitações do dia do pleito, uma linha por (seção, log, título, instante)."""
    pasta = Path(pasta or M.WORK / pleito)
    glob = (pasta / 'part-*.parquet').as_posix()
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE ev AS
        SELECT DISTINCT uf, municipality, zone, section, depth, CASE WHEN evento LIKE '{BE}%' THEN '{BE}' ELSE evento END AS evento, tid,
               strptime(ts, '%d/%m/%Y %H:%M:%S') - to_hours({A._fuso_sql()}) AS ts
        FROM read_parquet('{glob}', union_by_name=true)
        WHERE ts LIKE '{V.DIA[pleito]} %' AND app = 'VOTA' AND (evento IN ('{REG}', '{HAB}', '{EL}') OR evento LIKE '{BE}%')""")


def carrega_base(pleito):
    """Uma linha por seção, com o local de votação e os desfechos do turno."""
    ano, t = PLEITOS[pleito]
    b = pd.read_parquet(BASES / f'base_{ano}.parquet')
    d = b[['uf', 'municipality', 'zone', 'section', 'voting_place', 'municipio']].copy()
    for c in ('municipality', 'zone', 'section'):
        d[c] = d[c].astype('int64')
    d['aptos'], d['comp'], d['validos'] = b[f'{t}_aptos'], b[f'{t}_comp'], b[f'{t}_validos']
    d['nominais_ab'] = b[f'{t}_A'] + b[f'{t}_B']
    d['fatia_a'] = 100 * b[f'{t}_A'] / d['nominais_ab'].where(d['nominais_ab'] > 0)
    d['comparecimento'] = 100 * d['comp'] / d['aptos'].where(d['aptos'] > 0)
    d['manual'] = 100 * b[f'{t}_manual'] / d['comp'].where(d['comp'] > 0)
    d['encerramento_min'] = b[f'{t}_enc_min']
    d['local'] = (d['zone'].astype(str) + '|' + pd.to_numeric(d['voting_place'], errors='coerce').astype('Int64').astype(str)).where(
        d['voting_place'].notna())
    return d


def monta_reg(con, criterio):
    """reg: uma linha por (título, seção); rep: as de títulos em mais de uma seção, com o alcance pelo local de votação."""
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE reg AS
        SELECT r.*, coalesce(b.local, 'sem local|' || r.zone || '|' || r.section) AS local, b.local IS NULL AS sem_local
        FROM (SELECT tid, {SEC}, min(ts) AS ts, count(*) AS n_registros FROM ev WHERE evento = '{REG}' AND {criterio}
              GROUP BY tid, {SEC}) r LEFT JOIN base b USING ({SEC})""")
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE rep AS
        SELECT reg.*, t.n_secoes, t.alcance FROM reg JOIN (
            SELECT tid, count(*) AS n_secoes,
                   CASE WHEN count(DISTINCT uf) > 1 THEN '{ALCANCES[3]}'
                        WHEN count(DISTINCT municipality) > 1 THEN '{ALCANCES[2]}'
                        WHEN count(DISTINCT local) > 1 THEN '{ALCANCES[1]}' ELSE '{ALCANCES[0]}' END AS alcance
            FROM reg GROUP BY tid HAVING count(*) > 1) t USING (tid)""")


def menor_intervalo(a, b):
    """Menor distância (s) entre um instante de a e um de b, e se as duas sequências se intercalam no tempo."""
    a, b = np.sort(np.asarray(a, float)), np.sort(np.asarray(b, float))
    if not len(a) or not len(b):
        return None, False
    i = np.searchsorted(b, a)
    d = np.minimum(np.abs(a - b[np.clip(i, 0, len(b) - 1)]), np.abs(a - b[np.clip(i - 1, 0, len(b) - 1)]))
    return float(d.min()), bool(a[0] < b[-1] and b[0] < a[-1])


def efeito_no_predio(y, marca, predio, n_perm=N_PERM, seed=20261130):
    """Média de y nas seções marcadas menos a das não marcadas do mesmo prédio (só prédios com os dois tipos).

    Devolve a diferença média ponderada pelas seções marcadas e o valor-p bilateral de permutação da marca dentro do prédio."""
    d = pd.DataFrame({'y': np.asarray(y, float), 'm': np.asarray(marca, bool), 'p': np.asarray(predio, object)}).dropna()
    g = d.groupby('p')['m']
    d = d[(g.transform('sum') > 0) & (g.transform('sum') < g.transform('size'))].sort_values('p', kind='stable').reset_index(drop=True)
    if d.empty:
        return {'predios_mistos': 0, 'secoes_marcadas': 0, 'secoes_nao_marcadas': 0, 'diferenca': None, 'p_perm': None}
    cod = pd.factorize(d['p'])[0]
    yv, m = d['y'].to_numpy(), d['m'].to_numpy()
    n_p = cod.max() + 1
    tam, soma = np.bincount(cod, minlength=n_p), np.bincount(cod, weights=yv, minlength=n_p)

    def estat(mm):
        k = np.bincount(cod, weights=mm, minlength=n_p)                 # marcadas por prédio (constante nas permutações)
        s1 = np.bincount(cod, weights=yv * mm, minlength=n_p)
        dif = s1 / k - (soma - s1) / (tam - k)
        return float((dif * k).sum() / k.sum())

    obs = estat(m)
    rng = np.random.default_rng(seed)
    nulo = np.empty(n_perm)
    for i in range(n_perm):
        ordem = np.lexsort((rng.random(len(d)), cod))                    # ordem ao acaso dentro de cada prédio
        mm = np.empty(len(d), bool)
        mm[ordem] = m
        nulo[i] = estat(mm)
    return {'predios_mistos': int(n_p), 'secoes_marcadas': int(m.sum()), 'secoes_nao_marcadas': int((~m).sum()),
            'diferenca': round(obs, 4), 'nulo_p2_5': round(float(np.quantile(nulo, 0.025)), 4),
            'nulo_p97_5': round(float(np.quantile(nulo, 0.975)), 4),
            'p_perm': round(float((1 + (np.abs(nulo - nulo.mean()) >= abs(obs - nulo.mean())).sum()) / (n_perm + 1)), 4)}


def analisa(con, pleito, base):
    """Contagens de um pleito a partir das tabelas ev (eventos) e base (seções). Devolve (resumo, pares intermunicipais, marcas)."""
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    um = lambda sql: q(sql)[0][0]                # noqa: E731
    con.register('base_df', base)
    con.execute('CREATE OR REPLACE TEMP TABLE base AS SELECT * FROM base_df')
    r = {'pleito': pleito, 'criterios': {}}
    for nome, w in CRITERIOS.items():
        monta_reg(con, w)
        r['criterios'][nome] = {'secoes_com_registro': um(f'SELECT count(*) FROM (SELECT DISTINCT {SEC} FROM reg)'),
                                'titulos_distintos': um('SELECT count(DISTINCT tid) FROM reg'),
                                'repetidos': um('SELECT count(DISTINCT tid) FROM rep')}
    monta_reg(con, CRITERIOS[COMPARAVEL])             # daqui em diante, o critério comparável ao do levantamento
    r['alcance'] = {a: 0 for a in ALCANCES} | dict(q('SELECT alcance, count(DISTINCT tid) FROM rep GROUP BY 1'))
    r['repetidos_com_secao_sem_local_na_base'] = um('SELECT count(DISTINCT tid) FROM rep WHERE sem_local')
    r['repeticoes'] = {int(k) - 1: v for k, v in q('SELECT n_secoes, count(DISTINCT tid) FROM rep GROUP BY 1 ORDER BY 1')}
    con.execute(f'CREATE OR REPLACE TEMP TABLE sec_rep AS SELECT {SEC}, count(*) AS n_rep, '
                f"count(*) FILTER (alcance <> '{ALCANCES[0]}') AS n_rep_outro_local FROM rep GROUP BY {SEC}")
    r['secoes_com_repetido'] = um('SELECT count(*) FROM sec_rep')
    r['secoes_com_repetido_de_outro_local'] = um('SELECT count(*) FROM sec_rep WHERE n_rep_outro_local > 0')
    r['votos_nas_secoes'] = dict(zip(('comparecimento', 'validos', 'nominais_dos_dois_do_2o_turno'), q(
        f'SELECT sum(comp)::BIGINT, sum(validos)::BIGINT, sum(nominais_ab)::BIGINT FROM base SEMI JOIN sec_rep USING ({SEC})')[0]))
    # seções com exatamente quatro títulos no dia: quantos dos quatro aparecem em outra seção
    r['quatro_titulos'] = {'secoes': um(f'SELECT count(*) FROM (SELECT 1 FROM reg GROUP BY {SEC} HAVING count(*) = 4)')} | {
        int(k): v for k, v in q(f"""SELECT n, count(*) FROM (
            SELECT count(*) FILTER (EXISTS (SELECT 1 FROM rep WHERE rep.tid = reg.tid)) AS n FROM reg GROUP BY {SEC} HAVING count(*) = 4)
            GROUP BY 1 ORDER BY 1""")}
    # pares de seções com títulos em comum
    con.execute("""
        CREATE OR REPLACE TEMP TABLE pares AS
        SELECT a.uf uf1, a.municipality m1, a.zone z1, a.section s1, b.uf uf2, b.municipality m2, b.zone z2, b.section s2,
               count(*) AS titulos_em_comum, list(a.tid) AS tids
        FROM rep a JOIN rep b ON a.tid = b.tid AND (a.uf, a.municipality, a.zone, a.section) < (b.uf, b.municipality, b.zone, b.section)
        GROUP BY ALL""")
    r['pares_de_secoes'] = um('SELECT count(*) FROM pares')
    r['pares_por_titulos_em_comum'] = {int(k): v for k, v in q('SELECT titulos_em_comum, count(*) FROM pares GROUP BY 1 ORDER BY 1')}
    r['pares_4_ou_mais'] = um('SELECT count(*) FROM pares WHERE titulos_em_comum >= 4')
    r['pares_4_ou_mais_entre_municipios'] = um('SELECT count(*) FROM pares WHERE titulos_em_comum >= 4 AND (uf1, m1) <> (uf2, m2)')
    r['pares_intermunicipais'] = um('SELECT count(*) FROM pares WHERE (uf1, m1) <> (uf2, m2)')
    r['pares_interestaduais'] = um('SELECT count(*) FROM pares WHERE uf1 <> uf2')
    # entre municípios: registros e habilitações de cada lado (só contagens e instantes; o tid não sai daqui)
    inter = con.execute(f"""
        WITH p AS (SELECT uf1, m1, z1, s1, uf2, m2, z2, s2, unnest(tids) AS tid FROM pares WHERE (uf1, m1) <> (uf2, m2)),
             e AS (SELECT tid, {SEC}, list(epoch(ts)) FILTER (evento = '{REG}') AS reg, list(epoch(ts)) FILTER (evento = '{HAB}') AS hab,
                          count(*) FILTER (evento = '{EL}') > 0 AS el, count(*) FILTER (evento = '{BE}') AS be
                   FROM ev WHERE {CRITERIOS[COMPARAVEL]} GROUP BY tid, {SEC})
        SELECT p.* EXCLUDE (tid), ea.reg AS reg1, ea.hab AS hab1, eb.reg AS reg2, eb.hab AS hab2, ea.el AS el1, eb.el AS el2,
               ea.be AS be1, eb.be AS be2
        FROM p JOIN e ea ON ea.tid = p.tid AND (ea.uf, ea.municipality, ea.zone, ea.section) = (p.uf1, p.m1, p.z1, p.s1)
               JOIN e eb ON eb.tid = p.tid AND (eb.uf, eb.municipality, eb.zone, eb.section) = (p.uf2, p.m2, p.z2, p.s2)
        ORDER BY uf1, m1, z1, s1""").df()
    linhas = []
    nomes = base.drop_duplicates(['uf', 'municipality']).set_index(['uf', 'municipality'])['municipio']
    for x in inter.itertuples():
        reg1, reg2, hab1, hab2 = (list(v) if isinstance(v, (list, np.ndarray)) else [] for v in (x.reg1, x.reg2, x.hab1, x.hab2))
        i_reg, _ = menor_intervalo(reg1, reg2)
        i_hab, intercala = menor_intervalo(hab1, hab2)
        linhas.append({'pleito': pleito, 'uf_1': x.uf1, 'municipio_1': nomes.get((x.uf1, x.m1)), 'zona_1': x.z1, 'secao_1': x.s1,
                       'uf_2': x.uf2, 'municipio_2': nomes.get((x.uf2, x.m2)), 'zona_2': x.z2, 'secao_2': x.s2,
                       'registros_1': len(reg1), 'registros_2': len(reg2), 'menor_intervalo_entre_registros_s': i_reg,
                       'habilitacoes_1': len(hab1), 'habilitacoes_2': len(hab2), 'menor_intervalo_entre_habilitacoes_s': i_hab,
                       'habilitacoes_intercaladas': intercala, 'eleitor_da_secao_1': bool(x.el1), 'eleitor_da_secao_2': bool(x.el2),
                       'habilitacoes_pela_biometria_do_cadastro_1': int(x.be1), 'habilitacoes_pela_biometria_do_cadastro_2': int(x.be2)})
    inter = pd.DataFrame(linhas)
    if len(inter):
        dois = inter[(inter['habilitacoes_1'] > 0) & (inter['habilitacoes_2'] > 0)]
        r['intermunicipais_com_habilitacao'] = {
            'nos_dois_lados': len(dois), 'so_num_lado': int(((inter['habilitacoes_1'] > 0) ^ (inter['habilitacoes_2'] > 0)).sum()),
            'em_nenhum': int(((inter['habilitacoes_1'] == 0) & (inter['habilitacoes_2'] == 0)).sum()),
            'nos_dois_lados_intercaladas': int(dois['habilitacoes_intercaladas'].sum())}
        el = inter['eleitor_da_secao_1'].astype(int) + inter['eleitor_da_secao_2'].astype(int)
        be1, be2 = inter['habilitacoes_pela_biometria_do_cadastro_1'] > 0, inter['habilitacoes_pela_biometria_do_cadastro_2'] > 0
        r['intermunicipais_titular'] = {
            'numero_e_eleitor_de_uma_das_duas_secoes': int((el == 1).sum()), 'de_nenhuma': int((el == 0).sum()), 'das_duas': int((el == 2).sum()),
            'habilitou_pela_biometria_do_cadastro_num_lado': int((be1 ^ be2).sum()), 'nos_dois_lados': int((be1 & be2).sum()),
            'pelo_cadastro_num_lado_e_habilitacao_no_outro': int(((be1 & (inter['habilitacoes_2'] > 0)) | (be2 & (inter['habilitacoes_1'] > 0))).sum())}
    # habilitações do mesmo número em mais de uma seção, por alcance (todas as repetições)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE habs AS
        SELECT tid, {SEC}, count(*) AS n, min(ts) AS t0, max(ts) AS t1 FROM ev
        WHERE evento = '{HAB}' AND {CRITERIOS[COMPARAVEL]} GROUP BY tid, {SEC}""")
    r['repetidos_que_habilitaram'] = {a: {'em_mais_de_uma_secao': 0, 'com_janelas_sobrepostas': 0} for a in ALCANCES}
    for a, n, s in q("""
            SELECT alcance, count(*), count(*) FILTER (sobrepoe) FROM (
                SELECT h.tid, any_value(t.alcance) AS alcance,
                       -- sobrepõe: alguma seção começa a habilitar antes de outra terminar, e vice-versa
                       max(h.t0) < min(h.t1) AS sobrepoe
                FROM habs h JOIN (SELECT DISTINCT tid, alcance FROM rep) t USING (tid) GROUP BY h.tid HAVING count(*) > 1)
            GROUP BY 1"""):
        r['repetidos_que_habilitaram'][a] = {'em_mais_de_uma_secao': n, 'com_janelas_sobrepostas': s}
    marcas = con.execute(f'SELECT {SEC}, n_rep, n_rep_outro_local FROM sec_rep').df()
    tids = con.execute('SELECT DISTINCT tid, alcance FROM rep').df()
    secoes_por_tid = con.execute("SELECT tid, list(DISTINCT uf || '|' || municipality || '|' || zone || '|' || section) AS s "
                                 'FROM rep GROUP BY tid').df()
    return r, inter, marcas, tids.merge(secoes_por_tid, on='tid')


def compara_no_predio(base, marcas):
    """Seções com número repetido × as outras do mesmo prédio, por desfecho."""
    d = base.merge(marcas, on=['uf', 'municipality', 'zone', 'section'], how='left')
    d['predio'] = (d['uf'] + '|' + d['municipality'].astype(str) + '|' + d['local']).where(d['local'].notna())
    linhas = []
    for nome, marca in (('seção com algum número repetido', d['n_rep'].fillna(0) > 0),
                        ('seção com número repetido em outro local, município ou UF', d['n_rep_outro_local'].fillna(0) > 0)):
        for y in ('fatia_a', 'comparecimento', 'manual', 'encerramento_min'):
            linhas.append({'marca': nome, 'desfecho': y, **efeito_no_predio(d[y], marca, d['predio'])})
    return pd.DataFrame(linhas)


def entre_turnos(t1, t2):
    """Números repetidos nos dois turnos de 2026 (pelo tid, que usa a mesma chave nos dois)."""
    a, b = t1.set_index('tid'), t2.set_index('tid')
    comuns = a.index.intersection(b.index)
    mesmas = sum(set(a.at[t, 's']) == set(b.at[t, 's']) for t in comuns)
    alguma = sum(bool(set(a.at[t, 's']) & set(b.at[t, 's'])) for t in comuns)
    return {'distintos_nos_dois_turnos_somados': int(len(a.index.union(b.index))), 'repetidos_nos_dois_turnos': int(len(comuns)),
            'nas_mesmas_secoes': int(mesmas), 'com_alguma_secao_em_comum': int(alguma),
            'por_alcance_no_1o_turno': a.loc[comuns, 'alcance'].value_counts().to_dict(),
            'entre_municipios_nos_dois_turnos': int((a.loc[comuns, 'alcance'].isin(ALCANCES[2:]) & b.loc[comuns, 'alcance'].isin(ALCANCES[2:])).sum())}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute('SET enable_progress_bar = false')
    saida = {'aviso': 'descritivo — título repetido não indica irregularidade por si só; verificação criada depois do protocolo v1.0',
             'criterio_das_tabelas': COMPARAVEL, 'externo': EXTERNO, 'pleitos': {}}
    inter, efeitos, por_tid = [], [], {}
    for pleito in PLEITOS:
        base = carrega_base(pleito)
        carrega_eventos(con, pleito)
        r, i, marcas, por_tid[pleito] = analisa(con, pleito, base)
        ef = compara_no_predio(base, marcas)
        ef.insert(0, 'pleito', pleito)
        r['no_predio'] = ef.drop(columns='pleito').to_dict('records')
        saida['pleitos'][pleito] = r
        inter.append(i)
        efeitos.append(ef)
        print(pleito, json.dumps({k: v for k, v in r.items() if k != 'no_predio'}, ensure_ascii=False, default=str), flush=True)
    saida['dois_turnos_2026'] = entre_turnos(por_tid['2026-t1'], por_tid['2026-t2'])
    print(json.dumps(saida['dois_turnos_2026'], ensure_ascii=False), flush=True)
    grava = dict(sep=';', decimal=',', index=False, encoding='utf-8-sig')
    pd.concat(inter).to_csv(OUT / 'PP-MES-02_pares_entre_municipios.csv', **grava)
    pd.concat(efeitos).to_csv(OUT / 'PP-MES-02_secoes_com_repetido_x_predio.csv', **grava)
    linhas = []
    for pleito, r in saida['pleitos'].items():
        e = EXTERNO.get(pleito, {})
        for nome, c in r['criterios'].items():
            linhas.append({'pleito': pleito, 'medida': f'números repetidos — {nome}', 'varredura': c['repetidos'],
                           'levantamento': e.get('repetidos') if nome == COMPARAVEL else None})
        for a in ALCANCES:
            linhas.append({'pleito': pleito, 'medida': f'alcance — {a}', 'varredura': r['alcance'][a], 'levantamento': e.get('alcance', {}).get(a)})
        for k in sorted(set(r['repeticoes']) | set(e.get('repeticoes', {}))):
            linhas.append({'pleito': pleito, 'medida': f'números com {k} repetição(ões)', 'varredura': r['repeticoes'].get(k, 0),
                           'levantamento': e.get('repeticoes', {}).get(k, 0) if e else None})
        linhas += [{'pleito': pleito, 'medida': 'seções com algum número repetido', 'varredura': r['secoes_com_repetido'],
                    'levantamento': e.get('secoes_com_repetido')},
                   {'pleito': pleito, 'medida': 'comparecimento nessas seções (o levantamento diz "votos para presidente")',
                    'varredura': r['votos_nas_secoes']['comparecimento'], 'levantamento': e.get('votos_nas_secoes')},
                   {'pleito': pleito, 'medida': 'votos válidos nessas seções', 'varredura': r['votos_nas_secoes']['validos'],
                    'levantamento': None},
                   {'pleito': pleito, 'medida': 'pares de seções com 4 ou mais números em comum', 'varredura': r['pares_4_ou_mais'],
                    'levantamento': e.get('pares_4_ou_mais')},
                   {'pleito': pleito, 'medida': 'seções com exatamente 4 títulos no dia', 'varredura': r['quatro_titulos']['secoes'],
                    'levantamento': e.get('quatro_titulos', {}).get('secoes')}]
        for k in range(5):
            linhas.append({'pleito': pleito, 'medida': f'  das quais com {k} dos 4 em outra seção', 'varredura': r['quatro_titulos'].get(k, 0),
                           'levantamento': e.get('quatro_titulos', {}).get(k)})
        linhas.append({'pleito': pleito, 'medida': 'pares de seções de municípios diferentes', 'varredura': r['pares_intermunicipais'],
                       'levantamento': None})
    d2 = saida['dois_turnos_2026']
    linhas += [{'pleito': '2026 (dois turnos)', 'medida': 'números distintos com repetição em algum turno',
                'varredura': d2['distintos_nos_dois_turnos_somados'], 'levantamento': EXTERNO['dois_turnos']['distintos']},
               {'pleito': '2026 (dois turnos)', 'medida': 'números repetidos nos dois turnos', 'varredura': d2['repetidos_nos_dois_turnos'],
                'levantamento': EXTERNO['dois_turnos']['nos_dois_turnos']},
               {'pleito': '2026 (dois turnos)', 'medida': 'pares de seções de municípios diferentes',
                'varredura': sum(saida['pleitos'][p]['pares_intermunicipais'] for p in ('2026-t1', '2026-t2')),
                'levantamento': EXTERNO['dois_turnos']['pares_intermunicipais']},
               {'pleito': '2026 (dois turnos)', 'medida': 'pares de seções de UFs diferentes',
                'varredura': sum(saida['pleitos'][p]['pares_interestaduais'] for p in ('2026-t1', '2026-t2')),
                'levantamento': EXTERNO['dois_turnos']['interestaduais']}]
    t = pd.DataFrame(linhas)
    t['diferenca'] = t['varredura'] - t['levantamento']
    t.to_csv(OUT / 'PP-MES-02_varredura_x_levantamento.csv', **grava)
    (OUT / 'PP-MES-02.json').write_text(json.dumps(saida, ensure_ascii=False, indent=1, default=str), encoding='utf-8')


if __name__ == '__main__':
    main()
