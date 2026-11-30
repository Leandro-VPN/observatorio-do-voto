"""Testes de scripts/varredura_forense_c6b.py com dados sintéticos."""
import numpy as np
import pandas as pd
import varredura_forense_c6b as C


def _predios(n_predios=400, por_predio=8, efeito=0.0, seed=1):
    rng = np.random.default_rng(seed)
    g = np.repeat(np.arange(n_predios), por_predio)
    nivel = rng.normal(0, 5, n_predios)[g]                       # cada prédio tem seu nível: o efeito fixo tem de absorver
    x = (rng.random(len(g)) < 0.3 + 0.4 * (g % 2)).astype(float)  # o atributo é mais comum em metade dos prédios (confusão com o nível)
    y = 50 + nivel + 3.0 * (g % 2) + efeito * x + rng.normal(0, 1, len(g))
    return y, x, g


def test_fe_ols_recupera_o_efeito_e_ignora_a_diferenca_entre_predios():
    y, x, g = _predios(efeito=0.8)
    b, se, n, varia = C.fe_ols(y, x, g)
    assert abs(b[0] - 0.8) < 4 * se[0] and 0.02 < se[0] < 0.06 and n == len(y) and varia > 300
    y0, x0, g0 = _predios(efeito=0.0, seed=2)
    b0, se0, _, _ = C.fe_ols(y0, x0, g0)
    assert abs(b0[0]) < 3 * se0[0]                                # sem efeito, apesar de o atributo acompanhar o nível do prédio
    assert abs(np.polyfit(x0, y0, 1)[0]) > 0.5                    # a regressão sem efeito fixo se engana


def test_fe_ols_ignora_linhas_sem_dado_e_devolve_nan_sem_variacao():
    y, x, g = _predios()
    y[:10] = np.nan
    assert C.fe_ols(y, x, g)[2] == len(y) - 10
    b, se, _, varia = C.fe_ols(y, np.ones(len(y)), g)
    assert np.isnan(b[0]) and varia == 0


def test_residuo_z_tem_variancia_perto_de_um_sob_sorteio_binomial_e_acusa_secao_alterada():
    rng = np.random.default_rng(3)
    n_predios, por = 600, 6
    g = np.repeat(np.arange(n_predios), por)
    p_sec = np.clip(rng.normal(0.5, 0.12, n_predios)[g] + rng.normal(0, 0.04, len(g)), 0.05, 0.95)   # cada seção tem a sua fatia
    mud = rng.normal(0.02, 0.02, n_predios)[g]                                                        # mudança comum do prédio
    v = rng.integers(180, 320, len(g))
    d = pd.DataFrame({'predio': g, 't1_A': np.round(v * p_sec), 't1_B': v - np.round(v * p_sec)})
    a2 = rng.binomial(v, np.clip(d.t1_A / v + mud, 0.01, 0.99))
    d['t2_A'], d['t2_B'] = a2, v - a2
    z, _ = C.residuo_z(d)
    assert z.notna().all() and 0.8 < z.var() < 1.4 and abs(z.mean()) < 0.05
    d2 = d.copy()
    d2.loc[0, 't2_A'] += 40
    d2.loc[0, 't2_B'] -= 40
    z2, _ = C.residuo_z(d2)
    assert z2.iloc[0] > 4
    d3 = d[d.predio < 2].iloc[:4].copy()                         # prédio com menos de 3 seções não entra
    d3['predio'] = [0, 0, 1, 1]
    assert C.residuo_z(d3)[0].isna().all()
