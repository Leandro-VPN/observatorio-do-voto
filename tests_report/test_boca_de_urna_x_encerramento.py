"""Testes de scripts/boca_de_urna_x_encerramento.py com dados sintéticos."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import boca_de_urna_x_encerramento as B  # noqa: E402


def _base(n=4000, efeito_tardio=0.0, seed=1):
    """Seções em que o 2º turno segue taxas fixas de transferência do 1º; as do 'recorte' (encerram cedo) têm mais voto em B.
    `efeito_tardio` tira essa fração dos votos de B nas seções que encerram depois (comportamento diferente fora do recorte)."""
    rng = np.random.default_rng(seed)
    cedo = rng.random(n) < 0.3
    pb = np.where(cedo, 0.52, 0.44) + rng.normal(0, 0.05, n)
    comp = rng.integers(200, 320, n)
    b1 = rng.binomial(comp, np.clip(pb, 0.05, 0.9))
    resto = comp - b1
    a1 = rng.binomial(resto, 0.82)
    v14 = resto - a1
    b2 = b1 + rng.binomial(v14, 0.5)
    a2 = a1 + (v14 - (b2 - b1))
    tira = rng.binomial(b2, efeito_tardio) * (~cedo)
    b2, a2 = b2 - tira, a2 + tira
    z = np.zeros(n, int)
    return pd.DataFrame({'uf': 'XX', 'regiao5': np.where(np.arange(n) % 2 == 0, 'Norte', 'Sul'), 'municipality': np.arange(n) // 20, 'zone': 1,
                         'section': np.arange(n), 'desloc_h': 0.0, 'enc_local': np.where(cedo, 1020.5, 1023.0), 'enc_bsb': np.where(cedo, 1020.5, 1023.0),
                         't2_aptos': comp + 60, 't2_comp': comp, 't2_A': a2, 't2_B': b2, 't2_branco': z, 't2_nulo': z, 't2_validos': a2 + b2,
                         't1_aptos': comp + 60, 't1_comp': comp, 't1_A': a1, 't1_B': b1, 't1_v14': v14, 't1_v55': z, 't1_v70': z, 't1_branco': z,
                         't1_nulo': z, 't1_validos': comp, 'b22': b1, 'v22': comp})


def test_recorte_mais_favoravel_a_b_nao_engana_o_modelo_de_transferencia():
    d = _base()
    rec = B.recortes(d).set_index('recorte')
    cedo = rec.loc['até 17:00:59 no relógio LOCAL da urna (recorte da reportagem)']
    assert cedo['B_t2_pct'] - rec.loc['país (todas as seções)', 'B_t2_pct'] > 3          # o recorte difere do país por composição
    tr, _, _, _ = B.transferencia(d, np.random.default_rng(0))
    fora = tr[(tr.avaliado_em == 'seções fora do treino') & tr.modelo.str.contains('relógio local') & tr.modelo.str.contains('região')].iloc[0]
    assert abs(fora['erro_pp']) < 0.5                                                     # mesmo comportamento: previsão acerta


def test_modelo_de_transferencia_detecta_comportamento_diferente_depois():
    d = _base(efeito_tardio=0.08)
    tr, _, _, _ = B.transferencia(d, np.random.default_rng(0))
    fora = tr[(tr.avaliado_em == 'seções fora do treino') & tr.modelo.str.contains('relógio local') & tr.modelo.str.contains('região')].iloc[0]
    assert fora['erro_pp'] > 2.5                                                          # B previsto bem acima do real


def test_valor_p_bilateral():
    assert abs(B._p_bilateral(1.96) - 0.05) < 1e-3 and B._p_bilateral(0) == 1.0
