"""Placebo (30/11/2026) para os testes de dia/turno da carga × fatia de A com a estatística dos prédios mistos: o atributo de
carga de um pleito contra a fatia de A do OUTRO pleito nas mesmas seções (sem troca no CEFT). Se o placebo rejeita como o teste
real, a diferença entre as seções é anterior à carga. Saída: relatorios/verificacoes/varredura_forense/C8/C8-03_placebo_carga_x_voto_do_outro_pleito.csv.
Descritivo: não indica irregularidade por si só."""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import varredura_forense_c8 as C8  # noqa: E402

con = C8.duck()
KEY = C8.KEY
outro = {'2026-t1': ('P2022b', '2022-t2'), '2022-t2': ('P2026', '2026-t1')}
linhas = []
for pleito, rot in (('2026-t1', 'P2026'), ('2022-t2', 'P2022b')):
    d = C8._ceft_com_desfechos(pleito, rot, con)
    o = C8.carrega_indicadores(outro[pleito][0], KEY + ['share_a']).rename(columns={'share_a': 'share_a_outro'})
    d = d.merge(o, on=KEY, how='left')
    d = d[~d['troca'].astype(bool)]
    for uf in C8.UFS11:
        du = d[(d.uf == uf) & d['share_a'].notna() & d['share_a_outro'].notna()]
        for atributo in ('dia_carga', 'turno_carga'):
            if du[atributo].isna().all():
                continue
            for nome, col in (('real', 'share_a'), ('placebo', 'share_a_outro')):
                r, _ = C8.efeito_dentro_predio(du, col, atributo, predio='predio_id')
                linhas.append({'pleito_da_carga': pleito, 'uf': uf, 'atributo': atributo, 'teste': nome,
                               'desfecho': f'fatia de A em {pleito if nome == "real" else outro[pleito][1]}', 'n': r.get('n'),
                               'predios_mistos': r.get('predios_mistos'), 'estat': r.get('estat_ef_predio_mistos'),
                               'p95': r.get('perm_p95_mistos'), 'p': r.get('p_perm_mistos')})
        print(pleito, uf, flush=True)
t = pd.DataFrame(linhas)
t.to_csv(C8.OUT / 'C8-03_placebo_carga_x_voto_do_outro_pleito.csv', sep=';', decimal=',', index=False, encoding='utf-8-sig')
w = t.pivot_table(index=['pleito_da_carga', 'uf', 'atributo'], columns='teste', values=['estat', 'p']).reset_index()
w.columns = ['_'.join(c).strip('_') for c in w.columns]
pd.set_option('display.width', 220)
print(w.to_string())
for a, g in w.groupby('atributo'):
    print(a, '| real p<=0,01:', int((g.p_real <= 0.01).sum()), '| placebo p<=0,01:', int((g.p_placebo <= 0.01).sum()),
          '| os dois:', int(((g.p_real <= 0.01) & (g.p_placebo <= 0.01)).sum()), '| real sem placebo:',
          list((g[(g.p_real <= 0.01) & (g.p_placebo > 0.05)].pleito_da_carga + ' ' + g[(g.p_real <= 0.01) & (g.p_placebo > 0.05)].uf)))
print('== fim')
