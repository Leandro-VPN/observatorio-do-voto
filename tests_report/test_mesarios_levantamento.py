import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import mesarios_levantamento as L  # noqa: E402


def test_menor_intervalo_e_intercalacao():
    assert L.menor_intervalo([100, 500], [160, 900]) == (60.0, True)
    assert L.menor_intervalo([100, 200], [300, 400]) == (100.0, False)      # uma sequência inteira antes da outra
    assert L.menor_intervalo([], [1, 2]) == (None, False)


def _predios(n_predios, por_predio, efeito, seed):
    rng = np.random.default_rng(seed)
    predio = np.repeat(np.arange(n_predios), por_predio)
    marca = np.tile(np.arange(por_predio) == 0, n_predios)                   # uma seção marcada por prédio
    y = rng.normal(0, 1, len(predio)) + np.repeat(rng.normal(0, 5, n_predios), por_predio) + efeito * marca
    return y, marca, predio.astype(str)


def test_efeito_no_predio_acha_efeito_e_ignora_diferenca_entre_predios():
    y, marca, predio = _predios(400, 5, 0.5, 1)
    r = L.efeito_no_predio(y, marca, predio, n_perm=300)
    assert r['predios_mistos'] == 400 and r['secoes_marcadas'] == 400
    assert abs(r['diferenca'] - 0.5) < 0.15 and r['p_perm'] < 0.01
    y, marca, predio = _predios(400, 5, 0.0, 2)
    r = L.efeito_no_predio(y, marca, predio, n_perm=300)
    assert abs(r['diferenca']) < 0.15 and r['p_perm'] > 0.05


def test_efeito_no_predio_sem_predio_misto():
    r = L.efeito_no_predio([1.0, 2.0, 3.0, 4.0], [True, True, False, False], ['a', 'a', 'b', 'b'], n_perm=10)
    assert r['predios_mistos'] == 0 and r['diferenca'] is None


def _ev(linhas):
    cols = ['uf', 'municipality', 'zone', 'section', 'depth', 'evento', 'tid', 'ts']
    d = pd.DataFrame(linhas, columns=cols)
    d['ts'] = pd.to_datetime('2026-10-04') + pd.to_timedelta(d['ts'], unit='s')
    return d


def test_analisa_conta_por_criterio_alcance_e_habilitacao():
    base = pd.DataFrame({'uf': ['SP', 'SP', 'SP', 'RJ', 'ZZ'], 'municipality': [1, 1, 1, 9, 5], 'zone': [1, 1, 1, 2, 1], 'section': [10, 11, 12, 20, 30],
                         'voting_place': [100, 100, 200, 300, 1], 'municipio': ['A', 'A', 'A', 'B', 'X'], 'aptos': 300, 'comp': 200, 'validos': 190,
                         'nominais_ab': 180, 'fatia_a': 50.0, 'comparecimento': 66.7, 'manual': 1.0, 'encerramento_min': 5.0})
    base['local'] = base['zone'].astype(str) + '|' + base['voting_place'].astype(str)
    R, H = L.REG, L.HAB
    ev = _ev([('SP', 1, 1, 10, 0, R, 'mesmo_local', 100), ('SP', 1, 1, 11, 0, R, 'mesmo_local', 200),       # mesmo prédio
              ('SP', 1, 1, 10, 0, R, 'outro_local', 100), ('SP', 1, 1, 12, 0, R, 'outro_local', 300),       # outro prédio, mesmo município
              ('SP', 1, 1, 10, 0, R, 'outra_uf', 100), ('SP', 1, 1, 10, 0, R, 'outra_uf', 36000), ('RJ', 9, 2, 20, 0, R, 'outra_uf', 160),
              ('SP', 1, 1, 10, 0, H, 'outra_uf', 5000), ('RJ', 9, 2, 20, 0, H, 'outra_uf', 5100), ('RJ', 9, 2, 20, 0, H, 'outra_uf', 4000),
              ('SP', 1, 1, 10, 0, L.BE, 'outra_uf', 5000), ('SP', 1, 1, 10, 0, L.EL, 'outra_uf', 100),
              ('SP', 1, 1, 11, 0, R, 'so_aninhado', 100), ('SP', 1, 1, 12, 1, R, 'so_aninhado', 100),       # 2ª seção só em log aninhado
              ('SP', 1, 1, 12, 0, R, 'exterior', 100), ('ZZ', 5, 1, 30, 0, R, 'exterior', 100),
              ('SP', 1, 1, 12, 0, R, 'unico', 100)])
    con = duckdb.connect()
    con.register('ev_df', ev)
    con.execute('CREATE TEMP TABLE ev AS SELECT * FROM ev_df')
    r, inter, marcas, tids = L.analisa(con, '2026-t1', base)
    rep = [c['repetidos'] for c in r['criterios'].values()]
    assert rep == [5, 4, 3]                                    # todos; sem o exterior; sem o exterior e sem o log aninhado
    assert r['alcance'] == dict(zip(L.ALCANCES, (1, 1, 0, 1)))
    assert r['repeticoes'] == {1: 3} and r['secoes_com_repetido'] == 4 and r['secoes_com_repetido_de_outro_local'] == 3
    assert r['pares_intermunicipais'] == 1 and r['pares_interestaduais'] == 1
    assert len(inter) == 1 and 'tid' not in inter.columns     # a tabela de pares não leva o identificador
    x = inter.iloc[0]
    assert (x['registros_1'], x['registros_2'], x['menor_intervalo_entre_registros_s']) == (1, 2, 60.0)       # RJ vem antes de SP
    assert (x['habilitacoes_1'], x['habilitacoes_2'], x['menor_intervalo_entre_habilitacoes_s']) == (2, 1, 100.0)
    assert bool(x['habilitacoes_intercaladas']) and x['habilitacoes_pela_biometria_do_cadastro_2'] == 1 and bool(x['eleitor_da_secao_2'])
    assert r['intermunicipais_titular']['pelo_cadastro_num_lado_e_habilitacao_no_outro'] == 1
    assert set(tids['tid']) == {'mesmo_local', 'outro_local', 'outra_uf'}


def test_entre_turnos():
    t1 = pd.DataFrame({'tid': ['a', 'b', 'c'], 'alcance': [L.ALCANCES[0], L.ALCANCES[2], L.ALCANCES[0]], 's': [['1', '2'], ['3', '4'], ['5', '6']]})
    t2 = pd.DataFrame({'tid': ['a', 'b', 'd'], 'alcance': [L.ALCANCES[0], L.ALCANCES[0], L.ALCANCES[0]], 's': [['2', '1'], ['3', '9'], ['7', '8']]})
    r = L.entre_turnos(t1, t2)
    assert r['distintos_nos_dois_turnos_somados'] == 4 and r['repetidos_nos_dois_turnos'] == 2
    assert r['nas_mesmas_secoes'] == 1 and r['com_alguma_secao_em_comum'] == 2 and r['entre_municipios_nos_dois_turnos'] == 0
