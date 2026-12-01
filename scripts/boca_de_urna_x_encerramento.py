"""Boca de urna (Gerp, 2º turno de 2026) × resultado oficial por horário de encerramento da seção — país inteiro.

Pergunta: o resultado das "urnas encerradas até as 17h" coincidir com a boca de urna, e o resultado final não, indica mudança
de padrão depois das 17h? O voto de cada eleitor não tem horário ligado à escolha (o BU traz só totais da seção; o RDV é
embaralhado), então o que se pode medir é: (1) quais seções formam o recorte "até as 17h" e como elas votaram ANTES (1º turno
de 2026 e 2º turno de 2022); (2) o resultado por faixa de horário de encerramento, com esses dois placebos; (3) um modelo de
transferência de votos do 1º para o 2º turno ajustado só no recorte e aplicado a todas as outras seções do país; (4) a
distância entre a boca de urna e o resultado oficial, em erros-padrão, e onde ela se concentra por região.

Entrada: research/padroes_2t/base_2026.parquet e base_2022.parquet (uma linha por seção, todas as UFs e exterior; A = 13,
B = 22; t2_enc_min = encerramento no relógio da urna, hora local; t2_enc_bsb = em hora de Brasília; minutos desde 00:00).
Números da pesquisa: lidos do documento de uma página do instituto (FONTE_PDF, seis telas do painel; baixado em 28/11/2026,
sha256 ded0dca9…9ca9fc), que a reportagem de 27/11/2026 (FONTE_PESQUISA) reproduz. O documento é imagem: os números foram
transcritos à mão para as constantes abaixo.
Saída: relatorios/verificacoes/boca_de_urna_gerp/. Exploratório e descritivo: nada aqui indica irregularidade por si só.
  python scripts/boca_de_urna_x_encerramento.py"""
import json
import math
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE26 = ROOT / 'research' / 'padroes_2t' / 'base_2026.parquet'
BASE22 = ROOT / 'research' / 'padroes_2t' / 'base_2022.parquet'
RECEB = ROOT / 'relatorios' / 'verificacoes' / 'fechamento_2026t2' / 'secoes_fechamento_recebimento.parquet'
BU_SECOES = ROOT / 'research' / 'varredura_forense' / 'bu' / 'secoes_2026-t2.parquet'
OUT = ROOT / 'relatorios' / 'verificacoes' / 'boca_de_urna_gerp'
CSV = dict(sep=';', decimal=',', encoding='utf-8-sig', index=False)
FONTE_PESQUISA = 'https://claudiodantas.com.br/exclusivo-boca-de-urna-da-gerp-bateu-com-apuracao-das-urnas-ate-adiamento-da-votacao/'
FONTE_PDF = 'https://claudiodantas.com.br/wp-content/uploads/2026/11/GERP-PESQUISA-2o-TURNO-BOCA-DE-URNA-One_Page_tres_registros_19h.pdf'
# percentuais de B (candidato 22) em votos válidos, como aparecem no painel do instituto (resultados ponderados)
PESQUISA = {'17h': {'n': 4739, 'n_efetivo': 2060, 'B': 52.19, 'margem_declarada': 2.16, 'B_sem_ponderacao': 54.13},
            '19h': {'n': 6240, 'n_efetivo': 3216, 'B': 52.42, 'margem_declarada': 1.73, 'B_sem_ponderacao': 54.12}}
PESQUISA_REGIAO_19H = {'Sul': 64.60, 'Centro-Oeste': 59.27, 'Sudeste': 54.24, 'Nordeste': 42.30, 'Norte': 49.51}
PESQUISA_REGIAO_19H_N = {'Sul': 892, 'Centro-Oeste': 713, 'Sudeste': 2851, 'Nordeste': 1403, 'Norte': 381}
PESQUISA_REGIAO_17H = {'Sul': (64.21, 684), 'Sudeste': (54.40, 2103), 'Centro-Oeste': (58.54, 581), 'Nordeste': (40.44, 1069), 'Norte': (53.64, 302)}
# painel das 19h por UF: (B em %, entrevistas). "Demais UFs" (60 entrevistas, 35,21%) = AC, AP e RR, fora da tabela.
PESQUISA_UF_19H = {'SP': (56.20, 1320), 'RJ': (48.25, 807), 'MG': (55.28, 507), 'PR': (61.99, 367), 'RS': (61.58, 317), 'BA': (37.81, 313),
                   'PE': (43.05, 281), 'DF': (53.57, 249), 'GO': (57.18, 244), 'CE': (40.57, 210), 'ES': (51.97, 217), 'SC': (73.12, 208),
                   'RN': (42.17, 143), 'PA': (49.16, 124), 'PB': (46.86, 114), 'MT': (64.84, 114), 'MS': (69.27, 106), 'SE': (34.48, 102),
                   'AL': (58.14, 94), 'AM': (46.02, 83), 'PI': (35.44, 73), 'MA': (57.84, 73), 'TO': (67.42, 68), 'RO': (47.40, 46)}
PESQUISA_DEMAIS_UFS_19H = (35.21, 60)
# composição da amostra das 17h no painel (entrevistas por categoria; idade, escolaridade, renda, sexo e UF entram na ponderação)
PESQUISA_AMOSTRA_17H = {'escolaridade': {'Fundamental': 687, 'Médio': 1512, 'Superior': 2515},
                        'idade': {'16 a 24': 128, '25 a 34': 489, '35 a 44': 931, '45 a 59': 1455, '60 ou mais': 1696}}
RECORTE_REPORTAGEM = {'urnas': 150771, 'municipios': 5539, 'aptos': 46595358, 'B_t2': 52.39, 'A_t2': 47.61, 'B_t1': 51.0, 'A_t1': 41.4,
                      'ate_19h': {'urnas': 494824, 'B_t2': 48.25, 'A_t2': 51.75},
                      'criterio': 'horário local de encerramento inscrito no boletim de cada urna, até o minuto indicado, inclusive'}
LIM = 17 * 60 + 1          # "até as 17h" = encerramento antes de 17:01:00
FAIXAS = [(0, 1020.5, 'até 17:00:29'), (1020.5, 1021, '17:00:30–59'), (1021, 1022, '17:01'), (1022, 1023, '17:02'),
          (1023, 1025, '17:03–17:04'), (1025, 1030, '17:05–17:09'), (1030, 1050, '17:10–17:29'), (1050, 1140, '17:30–18:59'),
          (1140, 1e9, '19:00 em diante')]


def pct(a, b):
    return 100.0 * a / b if b else float('nan')


def carrega():
    c = duckdb.connect()
    d = c.execute(f"""
        SELECT a.uf, a.regiao, a.municipality, a.zone, a.section, a.desloc_h, a.t2_enc_min AS enc_local, a.t2_enc_bsb AS enc_bsb,
               a.t2_aptos, a.t2_comp, a.t2_A, a.t2_B, a.t2_branco, a.t2_nulo, a.t2_validos,
               a.t1_aptos, a.t1_comp, a.t1_A, a.t1_B, a.t1_v14, a.t1_v55, a.t1_v70, a.t1_branco, a.t1_nulo, a.t1_validos,
               b.t2_A AS a22, b.t2_B AS b22, b.t2_validos AS v22, b.t2_enc_min AS enc_local22, b.t2_enc_bsb AS enc_bsb22
        FROM read_parquet('{BASE26.as_posix()}') a
        LEFT JOIN read_parquet('{BASE22.as_posix()}') b USING (uf, municipality, zone, section)""").df()
    d22 = c.execute(f"SELECT uf, regiao, t2_enc_min AS enc_local, t2_enc_bsb AS enc_bsb, t2_A, t2_B, t2_validos, t2_aptos, t1_A, t1_B, t1_validos "
                    f"FROM read_parquet('{BASE22.as_posix()}')").df()
    c.close()
    d['regiao5'] = d['regiao'].replace({'Centro-Oeste (sem DF)': 'Centro-Oeste', 'Distrito Federal': 'Centro-Oeste'})
    return d, d22


def resumo(s, rot):
    return {'recorte': rot, 'secoes': int(len(s)), 'municipios': int(s.groupby(['uf', 'municipality']).ngroups) if 'municipality' in s else None,
            'aptos_t2': int(s['t2_aptos'].sum()), 'validos_t2': int(s['t2_validos'].sum()),
            'B_t2_pct': pct(s['t2_B'].sum(), s['t2_validos'].sum()), 'A_t2_pct': pct(s['t2_A'].sum(), s['t2_validos'].sum()),
            'B_t1_pct': pct(s['t1_B'].sum(), s['t1_validos'].sum()), 'A_t1_pct': pct(s['t1_A'].sum(), s['t1_validos'].sum()),
            'B_t1_dois_pct': pct(s['t1_B'].sum(), s['t1_A'].sum() + s['t1_B'].sum()),
            'B_2022t2_pct': pct(s['b22'].sum(), s['v22'].sum()) if 'b22' in s else None,
            'secoes_com_2022': int(s['v22'].notna().sum()) if 'v22' in s else None}


def recortes(d):
    """O recorte da reportagem (hora local do relógio da urna) e o mesmo corte em hora de Brasília, com os placebos."""
    tem = d['enc_local'].notna()
    lin = [resumo(d, 'país (todas as seções)'), resumo(d[tem], 'seções com horário de encerramento'),
           resumo(d[tem & (d.enc_local < LIM)], 'até 17:00:59 no relógio LOCAL da urna (recorte da reportagem)'),
           resumo(d[tem & (d.enc_local >= LIM)], 'depois de 17:00:59 no relógio local'),
           resumo(d[tem & (d.enc_local < 19 * 60 + 1)], 'até 19:00:59 no relógio LOCAL da urna (segundo recorte do documento)'),
           resumo(d[tem & (d.enc_bsb < LIM)], 'até 17:00:59 em hora de BRASÍLIA'),
           resumo(d[tem & (d.enc_bsb >= LIM)], 'depois de 17:00:59 em hora de Brasília'),
           resumo(d[tem & (d.enc_local < LIM) & (d.desloc_h > 0)], 'dentro do recorte: fusos de -1h e -2h (encerram às 16h/15h locais)'),
           resumo(d[tem & (d.enc_local < LIM) & (d.desloc_h <= 0)], 'dentro do recorte: fuso de Brasília ou adiantado'),
           resumo(d[tem & (d.desloc_h > 0)], 'todas as seções dos fusos de -1h e -2h')]
    return pd.DataFrame(lin)


def por_faixa(d):
    x = d[d['enc_bsb'].notna()]
    lin = []
    for a, b, nome in FAIXAS:
        r = resumo(x[(x.enc_bsb >= a) & (x.enc_bsb < b)], nome)
        lin.append(r)
    t = pd.DataFrame(lin).rename(columns={'recorte': 'encerramento_brasilia'})
    nac = resumo(d, 'x')
    t['dif_t2_vs_pais_pp'] = t['B_t2_pct'] - nac['B_t2_pct']
    t['dif_t1_vs_pais_pp'] = t['B_t1_pct'] - nac['B_t1_pct']
    t['dif_2022_vs_pais_pp'] = t['B_2022t2_pct'] - nac['B_2022t2_pct']
    t['ganho_B_t1_para_t2_pp'] = t['B_t2_pct'] - t['B_t1_pct']
    t['secoes_acum_pct'] = 100 * t['secoes'].cumsum() / t['secoes'].sum()
    return t


def recorte_por_regiao(d):
    """Dentro do recorte "até as 17h": quanto pesa cada região e quanto B teve nela, ao lado do país e da pesquisa."""
    x = d.copy()
    x['rec'] = x.enc_local < LIM
    g = x.groupby('regiao5').apply(lambda s: pd.Series({
        'secoes': len(s), 'secoes_no_recorte': int(s.rec.sum()), 'validos': s.t2_validos.sum(), 'validos_no_recorte': s.loc[s.rec, 't2_validos'].sum(),
        'B_t2_regiao_pct': pct(s.t2_B.sum(), s.t2_validos.sum()),
        'B_t2_no_recorte_pct': pct(s.loc[s.rec, 't2_B'].sum(), s.loc[s.rec, 't2_validos'].sum())}), include_groups=False).reset_index()
    g['pct_das_secoes_no_recorte'] = 100 * g['secoes_no_recorte'] / g['secoes']
    g['peso_no_pais_pct'] = 100 * g['validos'] / g['validos'].sum()
    g['peso_no_recorte_pct'] = 100 * g['validos_no_recorte'] / g['validos_no_recorte'].sum()
    g['B_pesquisa_19h_pct'] = g['regiao5'].map(PESQUISA_REGIAO_19H)
    g['pesquisa_menos_recorte_pp'] = g['B_pesquisa_19h_pct'] - g['B_t2_no_recorte_pct']
    return g.drop(columns=['validos', 'validos_no_recorte'])


def emissao_do_bu():
    """Tempo entre o encerramento e a emissão do BU (os dois no relógio da urna, gravados no BU assinado)."""
    if not BU_SECOES.exists():
        return {'status': 'NOT_COMPARABLE: base de BUs da varredura ausente'}
    c = duckdb.connect()
    fmt = "['%Y%m%dT%H%M%S', '%Y-%m-%dT%H:%M:%S']"
    r = c.execute(f"""SELECT count(*) n, quantile_cont(date_diff('second', e, em), [0.5, 0.9, 0.99]) q FROM (
        SELECT try_strptime(left(data_hora_encerramento, 19), {fmt}) e, try_strptime(left(data_hora_emissao, 19), {fmt}) em
        FROM read_parquet('{BU_SECOES.as_posix()}') WHERE erro IS NULL) WHERE e IS NOT NULL AND em IS NOT NULL""").fetchone()
    c.close()
    return {'bus': int(r[0]), 'segundos_p50': float(r[1][0]), 'segundos_p90': float(r[1][1]), 'segundos_p99': float(r[1][2])}


def recebimento(d):
    """Horário em que o TSE registrou o recebimento de cada boletim (sistema de resultados, todas as UFs): há um intervalo
    sem nenhum recebimento? Como votaram, nos dois turnos, as seções recebidas antes dele?"""
    if not RECEB.exists():
        return {'status': 'NOT_COMPARABLE: base de recebimento ausente'}, pd.DataFrame()
    c = duckdb.connect()
    r = c.execute(f"""SELECT uf, CAST(municipality AS BIGINT) municipality, CAST(zone AS BIGINT) zone, CAST(section AS BIGINT) section,
        recebimento FROM read_parquet('{RECEB.as_posix()}') WHERE recebimento IS NOT NULL""").df()
    c.close()
    seg = (r['recebimento'].dt.hour * 3600 + r['recebimento'].dt.minute * 60 + r['recebimento'].dt.second).to_numpy()
    o = np.sort(seg[(seg >= 17 * 3600)])
    i = int(np.argmax(np.diff(o)))                       # maior intervalo sem recebimento depois das 17h
    ini, fim = int(o[i]), int(o[i + 1])
    r['grupo'] = np.where(seg <= ini, 'recebidas antes do intervalo', 'recebidas depois do intervalo')
    r['onde'] = np.where(r.uf == 'ZZ', 'exterior', 'Brasil')
    x = r.merge(d, on=['uf', 'municipality', 'zone', 'section'], how='inner')
    t = x.groupby(['grupo', 'onde']).apply(lambda s: pd.Series({
        'secoes': len(s), 'ufs': s.uf.nunique(), 'validos_t2': s.t2_validos.sum(), 'B_t2_pct': pct(s.t2_B.sum(), s.t2_validos.sum()),
        'B_t1_pct': pct(s.t1_B.sum(), s.t1_validos.sum()), 'A_t1_pct': pct(s.t1_A.sum(), s.t1_validos.sum())}), include_groups=False).reset_index()

    def hms(v):
        return f'{v // 3600:02d}:{v % 3600 // 60:02d}:{v % 60:02d}'
    return {'secoes_com_recebimento': int(len(r)), 'ufs': int(r.uf.nunique()), 'ultimo_recebimento_antes_do_intervalo': hms(ini),
            'primeiro_recebimento_depois_do_intervalo': hms(fim), 'minutos_sem_recebimento': (fim - ini) / 60,
            'recebidas_antes_do_intervalo': int((seg <= ini).sum()), 'recebidas_antes_das_17h': int((seg < 17 * 3600).sum())}, t


def figura(fx):
    """Diferença da faixa para a média do país, nos três pleitos, nas MESMAS seções (ordenadas pelo encerramento de 2026-t2)."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    tinta, tinta2, fundo = '#0b0b0b', '#52514e', '#fcfcfb'
    series = [('dif_t2_vs_pais_pp', '2º turno de 2026', '#2a78d6', 'o'), ('dif_t1_vs_pais_pp', '1º turno de 2026', '#eb6834', 's'),
              ('dif_2022_vs_pais_pp', '2º turno de 2022', '#1baf7a', '^')]
    fig, ax = plt.subplots(figsize=(10.5, 5.6), dpi=150)
    fig.patch.set_facecolor(fundo)
    ax.set_facecolor(fundo)
    xs = np.arange(len(fx))
    ax.axhline(0, color=tinta2, lw=0.8)
    for col, nome, cor, m in series:
        ax.plot(xs, fx[col], color=cor, lw=2, marker=m, ms=7, mec=fundo, mew=1.5, label=nome)
    for col, nome, cor, m in series[:1]:
        for i in (0, 6):
            ax.annotate(f'{fx[col].iloc[i]:+.1f}'.replace('.', ','), (xs[i], fx[col].iloc[i]), textcoords='offset points', xytext=(0, 10 if i == 0 else -17), ha='center',
                        fontsize=9, color=tinta)
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{r.encerramento_brasilia}\n{r.secoes:,} seções".replace(',', '.') for r in fx.itertuples()], fontsize=8, color=tinta2)
    ax.set_ylabel('voto no candidato 22: faixa − média do país (pontos percentuais)', fontsize=9, color=tinta2)
    ax.set_xlabel('horário de encerramento da seção no 2º turno de 2026 (hora de Brasília)', fontsize=9, color=tinta2)
    ax.set_title('As seções que encerram primeiro já votavam mais no candidato 22 no 1º turno e em 2022', fontsize=12, color=tinta, loc='left', pad=14)
    ax.grid(axis='y', color='#e4e3df', lw=0.6)
    ax.set_axisbelow(True)
    for sp in ('top', 'right', 'left'):
        ax.spines[sp].set_visible(False)
    ax.spines['bottom'].set_color('#c3c2b7')
    ax.tick_params(axis='y', colors=tinta2, labelsize=9, length=0)
    ax.tick_params(axis='x', length=0)
    leg = ax.legend(loc='upper right', frameon=False, fontsize=9, title='Mesmas seções, três eleições')
    leg.get_title().set_color(tinta2)
    leg.get_title().set_fontsize(9)
    for t in leg.get_texts():
        t.set_color(tinta)
    fig.text(0.01, 0.01, 'Fonte: boletins de urna do TSE (499.176 seções). Votos válidos; em 2022, candidato 22 = Bolsonaro. Descritivo: não indica irregularidade por si só.',
             fontsize=7.5, color=tinta2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    f = OUT / 'resultado_por_horario_de_encerramento.png'
    fig.savefig(f, facecolor=fundo)
    plt.close(fig)
    return f


def composicao(d):
    """Diferença recorte − país decomposta: quanto vem de o recorte ter outra mistura de UFs e quanto de diferença dentro da UF."""
    x = d[d['enc_local'].notna()].copy()
    x['no_recorte'] = x.enc_local < LIM
    g = x.groupby('uf').apply(lambda s: pd.Series({
        'regiao': s['regiao5'].iloc[0], 'fuso_h': float(s['desloc_h'].median()), 'secoes': len(s), 'secoes_no_recorte': int(s.no_recorte.sum()),
        'validos': s.t2_validos.sum(), 'validos_no_recorte': s.loc[s.no_recorte, 't2_validos'].sum(),
        'B_t2_uf': pct(s.t2_B.sum(), s.t2_validos.sum()), 'B_t2_no_recorte': pct(s.loc[s.no_recorte, 't2_B'].sum(), s.loc[s.no_recorte, 't2_validos'].sum()),
        'B_t1_uf': pct(s.t1_B.sum(), s.t1_validos.sum()), 'B_t1_no_recorte': pct(s.loc[s.no_recorte, 't1_B'].sum(), s.loc[s.no_recorte, 't1_validos'].sum())}),
        include_groups=False).reset_index()
    g['pct_das_secoes_da_uf_no_recorte'] = 100 * g['secoes_no_recorte'] / g['secoes']
    g['peso_no_pais_pct'] = 100 * g['validos'] / g['validos'].sum()
    g['peso_no_recorte_pct'] = 100 * g['validos_no_recorte'] / g['validos_no_recorte'].sum()
    pais = pct(x.t2_B.sum(), x.t2_validos.sum())
    rec = pct(x.loc[x.no_recorte, 't2_B'].sum(), x.loc[x.no_recorte, 't2_validos'].sum())
    # recorte com a mistura de UFs do recorte, mas cada UF votando como a UF inteira
    so_mistura = float((g['peso_no_recorte_pct'] * g['B_t2_uf']).sum() / 100)
    dec = {'B_t2_pais': pais, 'B_t2_recorte': rec, 'diferenca_pp': rec - pais, 'por_mistura_de_ufs_pp': so_mistura - pais,
           'por_diferenca_dentro_da_uf_pp': rec - so_mistura}
    return g.sort_values('pct_das_secoes_da_uf_no_recorte', ascending=False), dec


COLS_T1 = ['t1_B', 't1_A', 't1_v14', 't1_v55', 't1_v70', 't1_bn', 't1_abst']


def _x(s):
    x = s.assign(t1_bn=s.t1_branco + s.t1_nulo, t1_abst=(s.t1_aptos - s.t1_comp).clip(lower=0))
    return x[COLS_T1].to_numpy(float)


def transferencia(d, rng):
    """Modelo de transferência do 1º para o 2º turno. Em cada seção: votos de B (e de A) no 2º turno = soma, sobre o que os
    eleitores da seção fizeram no 1º turno (B, A, 14, 55, 70, branco/nulo, abstenção), de uma taxa de transferência comum.
    As taxas são ajustadas (mínimos quadrados sobre contagens, sem intercepto) SÓ nas seções do recorte "até as 17h" e
    aplicadas às demais. Se o comportamento do eleitor fosse outro nas seções que encerraram depois, a previsão erraria."""
    x = d[d['enc_local'].notna() & d['t1_validos'].gt(0) & d['t2_validos'].gt(0)].reset_index(drop=True)
    x['no_recorte'] = x.enc_local < LIM
    X = _x(x)
    lin, coefs = [], []

    def ajusta(treino, rot, por_regiao):
        pa, pb = np.zeros(len(x)), np.zeros(len(x))
        grupos = x['regiao5'] if por_regiao else pd.Series('país', index=x.index)
        for g_, idx in grupos.groupby(grupos).groups.items():
            idx = np.asarray(idx)
            tr = idx[treino[idx]]
            if len(tr) < 200:
                tr = np.flatnonzero(treino)
            cb = np.linalg.lstsq(X[tr], x.t2_B.to_numpy(float)[tr], rcond=None)[0]
            ca = np.linalg.lstsq(X[tr], x.t2_A.to_numpy(float)[tr], rcond=None)[0]
            pb[idx], pa[idx] = X[idx] @ cb, X[idx] @ ca
            coefs.append({'modelo': rot, 'grupo': g_, 'secoes_de_treino': int(len(tr)), **{f'para_B_de_{c_}': v for c_, v in zip(COLS_T1, cb)},
                          **{f'para_A_de_{c_}': v for c_, v in zip(COLS_T1, ca)}})
        fora = ~treino
        for nome, m in (('seções fora do treino', fora), ('país inteiro', np.ones(len(x), bool))):
            lin.append({'modelo': rot, 'avaliado_em': nome, 'secoes': int(m.sum()), 'B_previsto_pct': pct(pb[m].sum(), pb[m].sum() + pa[m].sum()),
                        'B_real_pct': pct(x.t2_B[m].sum(), x.t2_validos[m].sum()),
                        'erro_pp': pct(pb[m].sum(), pb[m].sum() + pa[m].sum()) - pct(x.t2_B[m].sum(), x.t2_validos[m].sum()),
                        'votos_B_previstos': float(pb[m].sum()), 'votos_B_reais': int(x.t2_B[m].sum())})
        return pb, pa

    rec = x['no_recorte'].to_numpy()
    ajusta(rec, 'treino no recorte "até 17h" (relógio local), taxas nacionais', False)
    pb, pa = ajusta(rec, 'treino no recorte "até 17h" (relógio local), taxas por região', True)
    ajusta(~rec, 'treino FORA do recorte, taxas por região (sentido inverso)', True)
    ajusta((x.enc_bsb < LIM).to_numpy(), 'treino até 17:00:59 em hora de Brasília, taxas por região', True)
    # referência: quanto erra o mesmo modelo treinado em 30% das seções tiradas ao acaso (20 sorteios)
    erros = []
    for _ in range(20):
        tr = rng.random(len(x)) < rec.mean()
        n0 = len(lin)
        ajusta(tr, 'x', True)
        erros.append(lin[n0]['erro_pp'])
        del lin[n0:], coefs[-5:]
    ref = {'erro_pp_media_abs_treino_aleatorio': float(np.mean(np.abs(erros))), 'erro_pp_max_abs_treino_aleatorio': float(np.max(np.abs(erros))),
           'fracao_de_treino': float(rec.mean())}
    x['B_prev'], x['A_prev'] = pb, pa
    por_reg = x[~rec].groupby('regiao5').apply(lambda s: pd.Series({
        'secoes': len(s), 'B_previsto_pct': pct(s.B_prev.sum(), s.B_prev.sum() + s.A_prev.sum()), 'B_real_pct': pct(s.t2_B.sum(), s.t2_validos.sum())}),
        include_groups=False).reset_index()
    por_reg['erro_pp'] = por_reg['B_previsto_pct'] - por_reg['B_real_pct']
    return pd.DataFrame(lin), pd.DataFrame(coefs), por_reg, ref


def controle_2022(d22):
    """O mesmo recorte (encerramento até 17:00:59 no relógio local) no 2º turno de 2022."""
    x = d22[d22['enc_local'].notna()]
    r = x[x.enc_local < LIM]
    return {'secoes_com_horario': int(len(x)), 'secoes_no_recorte': int(len(r)), 'B_2022t2_pais_pct': pct(d22.t2_B.sum(), d22.t2_validos.sum()),
            'B_2022t2_recorte_pct': pct(r.t2_B.sum(), r.t2_validos.sum()),
            'diferenca_pp': pct(r.t2_B.sum(), r.t2_validos.sum()) - pct(d22.t2_B.sum(), d22.t2_validos.sum())}


def _p_bilateral(z):
    return math.erfc(abs(z) / math.sqrt(2))


def pesquisa_x_oficial(d):
    of = pct(d.t2_B.sum(), d.t2_validos.sum())
    lin = []
    for k, p in PESQUISA.items():
        ep_simples = 100 * math.sqrt(0.25 / p['n'])
        ep = p['margem_declarada'] / 1.96                  # a margem do painel já usa o n efetivo (ponderação)
        z = (p['B'] - of) / ep
        lin.append({'parcial': k, 'entrevistas': p['n'], 'n_efetivo': p['n_efetivo'], 'B_pesquisa_pct': p['B'], 'B_sem_ponderacao_pct': p['B_sem_ponderacao'],
                    'B_oficial_pct': of, 'diferenca_pp': p['B'] - of, 'erro_padrao_amostra_simples_pp': ep_simples,
                    'efeito_de_desenho': p['n'] / p['n_efetivo'], 'erro_padrao_usado_pp': ep, 'margem_95_pp': p['margem_declarada'], 'z': z,
                    'p_bilateral_so_erro_amostral': _p_bilateral(z)})
    reg = d.groupby('regiao5').apply(lambda s: pd.Series({
        'validos_t2': s.t2_validos.sum(), 'B_oficial_t2_pct': pct(s.t2_B.sum(), s.t2_validos.sum()), 'B_oficial_t1_pct': pct(s.t1_B.sum(), s.t1_validos.sum()),
        'A_oficial_t1_pct': pct(s.t1_A.sum(), s.t1_validos.sum()),
        'B_2022t2_pct': pct(s.b22.sum(), s.v22.sum()),
        # teto: B fica com todos os seus votos do 1º turno e com TODOS os votos dos candidatos eliminados, e o comparecimento não muda
        'teto_B_t2_pct': pct(s.t1_B.sum() + s.t1_v14.sum() + s.t1_v55.sum() + s.t1_v70.sum(), s.t1_validos.sum())}), include_groups=False).reset_index()
    reg = reg[reg.regiao5.isin(PESQUISA_REGIAO_19H)].copy()
    reg['B_pesquisa_19h_pct'] = reg.regiao5.map(PESQUISA_REGIAO_19H)
    reg['pesquisa_menos_oficial_pp'] = reg['B_pesquisa_19h_pct'] - reg['B_oficial_t2_pct']
    reg['peso_pct'] = 100 * reg['validos_t2'] / reg['validos_t2'].sum()
    reg['contribuicao_para_a_diferenca_nacional_pp'] = reg['peso_pct'] * reg['pesquisa_menos_oficial_pp'] / 100
    reg['pesquisa_acima_do_teto'] = reg['B_pesquisa_19h_pct'] > reg['teto_B_t2_pct']
    nac = {'pesquisa_regioes_ponderadas_pelo_voto_oficial_pct': float((reg.peso_pct * reg.B_pesquisa_19h_pct).sum() / 100),
           'oficial_5_regioes_pct': float((reg.peso_pct * reg.B_oficial_t2_pct).sum() / 100)}
    return pd.DataFrame(lin), reg, nac


def pesquisa_por_uf(d):
    """Painel das 19h por UF × resultado oficial da UF. O erro-padrão de cada UF é o de amostra simples multiplicado pela raiz
    do efeito de desenho do painel inteiro (entrevistas / n efetivo): aproximação, porque o painel não informa o n efetivo
    por UF. Serve para ver se as diferenças por UF têm um sentido só ou os dois, e onde se concentram."""
    g = d.groupby('uf').apply(lambda s: pd.Series({'regiao': s['regiao5'].iloc[0], 'validos_t2': s.t2_validos.sum(),
                                                   'B_oficial_pct': pct(s.t2_B.sum(), s.t2_validos.sum()),
                                                   'B_oficial_t1_pct': pct(s.t1_B.sum(), s.t1_validos.sum())}), include_groups=False).reset_index()
    g['peso_no_pais_pct'] = 100 * g['validos_t2'] / g['validos_t2'].sum()
    g = g[g.uf.isin(PESQUISA_UF_19H)].copy()
    g['B_pesquisa_pct'] = g.uf.map(lambda u: PESQUISA_UF_19H[u][0])
    g['entrevistas'] = g.uf.map(lambda u: PESQUISA_UF_19H[u][1])
    g['pct_da_amostra'] = 100 * g['entrevistas'] / PESQUISA['19h']['n']
    g['pesquisa_menos_oficial_pp'] = g['B_pesquisa_pct'] - g['B_oficial_pct']
    deff = PESQUISA['19h']['n'] / PESQUISA['19h']['n_efetivo']
    g['erro_padrao_pp'] = 100 * np.sqrt(deff * g['B_oficial_pct'] / 100 * (1 - g['B_oficial_pct'] / 100) / g['entrevistas'])
    g['z'] = g['pesquisa_menos_oficial_pp'] / g['erro_padrao_pp']
    w = g['validos_t2'] / g['validos_t2'].sum()
    ne = g.regiao == 'Nordeste'
    res = {'ufs_na_tabela': int(len(g)), 'peso_das_ufs_da_tabela_no_pais_pct': float(g['peso_no_pais_pct'].sum()),
           'pesquisa_ufs_ponderadas_pelo_voto_oficial_pct': float((w * g['B_pesquisa_pct']).sum()),
           'oficial_nas_mesmas_ufs_pct': float((w * g['B_oficial_pct']).sum()),
           'ufs_com_z_acima_de_2': g.loc[g.z > 2, 'uf'].tolist(), 'ufs_com_z_abaixo_de_menos_2': g.loc[g.z < -2, 'uf'].tolist(),
           'qui_quadrado': float((g['z'] ** 2).sum()), 'graus': int(len(g)), 'efeito_de_desenho_usado': deff,
           'ufs_do_nordeste_com_pesquisa_acima_do_oficial': int((g.loc[g.regiao == 'Nordeste', 'pesquisa_menos_oficial_pp'] > 0).sum()),
           'ufs_fora_do_nordeste_acima_e_abaixo': [int((g.loc[g.regiao != 'Nordeste', 'pesquisa_menos_oficial_pp'] > 0).sum()),
                                                   int((g.loc[g.regiao != 'Nordeste', 'pesquisa_menos_oficial_pp'] < 0).sum())],
           'nordeste_entrevistas': int(g.loc[ne, 'entrevistas'].sum()), 'nordeste_pct_da_amostra': float(g.loc[ne, 'pct_da_amostra'].sum()),
           'nordeste_peso_no_pais_pct': float(g.loc[ne, 'peso_no_pais_pct'].sum()),
           'contribuicao_do_nordeste_pp': float((w[ne] * g.loc[ne, 'pesquisa_menos_oficial_pp']).sum()),
           'contribuicao_das_demais_pp': float((w[~ne] * g.loc[~ne, 'pesquisa_menos_oficial_pp']).sum())}
    am = {k: {c: round(100 * v / sum(x.values()), 1) for c, v in x.items()} for k, x in PESQUISA_AMOSTRA_17H.items()}
    res['amostra_17h_pct'] = am
    return g.sort_values('pesquisa_menos_oficial_pp', ascending=False).drop(columns=['validos_t2']), res


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261128)
    d, d22 = carrega()
    rec = recortes(d)
    fx = por_faixa(d)
    comp, dec = composicao(d)
    tr, coefs, tr_reg, ref = transferencia(d, rng)
    pq_, reg, nac = pesquisa_x_oficial(d)
    c22 = controle_2022(d22)
    puf, puf_res = pesquisa_por_uf(d)
    rreg = recorte_por_regiao(d)
    emis = emissao_do_bu()
    receb, receb_t = recebimento(d)
    fig = figura(fx)
    x = d[d['enc_bsb'].notna()]
    relogio = {f'encerradas_ate_{h}_brasilia_pct_das_secoes': 100 * float((x.enc_bsb < m).mean())
               for h, m in (('17h01', 1021), ('17h06', 1026), ('17h10', 1030), ('17h30', 1050), ('19h00', 1140))}
    relogio.update({f'votos_validos_em_secoes_encerradas_ate_{h}_brasilia_pct': 100 * float(x.loc[x.enc_bsb < m, 't2_validos'].sum() / x.t2_validos.sum())
                    for h, m in (('17h06', 1026), ('17h30', 1050), ('19h00', 1140))})
    for nome, t in (('recortes', rec), ('por_faixa_de_encerramento', fx), ('composicao_por_uf', comp), ('transferencia_previsao', tr),
                    ('transferencia_taxas', coefs), ('transferencia_por_regiao_fora_do_recorte', tr_reg), ('pesquisa_x_oficial', pq_),
                    ('pesquisa_x_oficial_por_regiao', reg), ('recorte_por_regiao', rreg), ('pesquisa_x_oficial_por_uf', puf), ('recebimento_antes_e_depois_do_intervalo', receb_t)):
        t.to_csv(OUT / f'{nome}.csv', **CSV)
    res = {'fonte_pesquisa': FONTE_PESQUISA, 'fonte_pdf': FONTE_PDF, 'pesquisa_por_uf': puf_res, 'pesquisa': PESQUISA, 'recorte_da_reportagem': RECORTE_REPORTAGEM,
           'recorte_reproduzido': rec.iloc[2].to_dict(), 'recorte_19h_reproduzido': rec.iloc[4].to_dict(), 'pais': rec.iloc[0].to_dict(), 'decomposicao_recorte_menos_pais': dec,
           'controle_2022': c22, 'transferencia_referencia_aleatoria': ref, 'pesquisa_nacional_pelas_regioes': nac, 'relogio': relogio,
           'emissao_do_bu_apos_encerramento': emis, 'recebimento_no_tse': receb, 'figura': str(fig.relative_to(ROOT).as_posix()) if fig else None,
           'secoes': int(len(d)), 'secoes_sem_horario': int(d['enc_local'].isna().sum()), 'ufs': int(d.uf.nunique())}
    (OUT / 'resumo.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding='utf-8')
    pd.set_option('display.width', 250, 'display.max_columns', 30, 'display.float_format', lambda v: f'{v:,.3f}')
    for t in (rec, fx.drop(columns=['municipios', 'aptos_t2', 'A_t2_pct', 'secoes_com_2022']), tr.drop(columns=['votos_B_previstos', 'votos_B_reais']),
              tr_reg, pq_, reg.drop(columns=['validos_t2']), rreg):
        print(t.to_string(), '\n')
    print(receb_t.to_string(), '\n')
    print(puf.to_string(), '\n')
    print(json.dumps({'pesquisa_por_uf': puf_res, 'recebimento': receb, 'emissao': emis, 'decomposicao': dec, 'controle_2022': c22, 'ref': ref, 'nac': nac, 'relogio': relogio}, ensure_ascii=False, indent=1, default=float))


if __name__ == '__main__':
    main()
