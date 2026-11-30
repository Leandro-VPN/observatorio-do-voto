"""Varredura forense — camada C6 (entre eleições: estabilidade e regimes), checagens C6-03 e C6-06 a C6-13.

Estas checagens estavam no mapa de 04/11/2026 e ficaram sem código quando o disco antigo se perdeu. Foram escritas em
29/11/2026 sobre as bases refeitas, com o país inteiro em vez das 11 UFs do desenho original:
  research/padroes_2t/base_<ano>.parquet                      votos por seção, 1º e 2º turno (2014, 2018, 2022, 2026)
  research/varredura_forense/logs/logs_<pleito>.parquet       uma linha por logd.dat (modelo da urna, contingência, habilitação)
  research/varredura_forense/bu/secoes_<pleito>.parquet       BU decodificado (data de carga, tipo de arquivo)
  research/bu/<pleito>/<UF>_GOVERNADOR.parquet                BWEB de governador (11 UFs)

  C6-03  modelo da urna × resultado e processo, dentro do prédio, com placebo no outro pleito
  C6-06  número da seção (ordem no prédio, paridade, seção nova) × resultado e processo
  C6-07  calendário da carga (dias antes do pleito, ordem na zona, carga no dia) × resultado e processo
  C6-08  forma da distribuição do resíduo z por pleito, UF e tamanho da seção
  C6-09  estrutura de dependência entre variáveis de processo e resultado, por pleito
  C6-10  vínculo de seção entre pleitos (mantida, realocada, eleitorado alterado, nova, extinta)
  C6-11  resíduo de presidente × resíduo de governador na mesma seção (mesma urna, cargos diferentes)
  C6-12  regime por UF: estabilidade dos postos entre pleitos e relação com a composição do parque de urnas
  C6-13  troca de urna no dia e boletim por equipamento de recuperação × vizinhas do mesmo prédio

Tudo exploratório e descritivo: associação dentro do prédio não é efeito causal, e nada aqui indica irregularidade por si
só. Convenções: A = candidato 13; fatia de A sobre A + B; erro-padrão agrupado por prédio; "placebo" = o atributo de um
pleito contra o desfecho das MESMAS seções no outro pleito (se "explica" igual, é composição do lugar, não o atributo).
Saída: relatorios/verificacoes/varredura_forense/C6/C6-<nn>_*.csv e atualização de C6_resumo.json.
  python scripts/varredura_forense_c6b.py [C6-03 C6-06 ...]"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / 'research'
OUT = ROOT / 'relatorios' / 'verificacoes' / 'varredura_forense' / 'C6'
CSV = dict(sep=';', decimal=',', encoding='utf-8-sig', index=False)
KEY = ['uf', 'municipality', 'zone', 'section']
PREDIO = ['uf', 'municipality', 'zone', 'voting_place']
DIA = {'2022-t1': '02/10/2022', '2022-t2': '30/10/2022', '2026-t1': '04/10/2026', '2026-t2': '25/10/2026'}
ANTIGAS = ('UE2009', 'UE2010', 'UE2011', 'UE2013', 'UE2015')
SEED = 20261129
DESFECHOS = {'fatia_a': 'fatia de A no 2º turno (p.p.)', 'swing': 'variação da fatia de A do 1º para o 2º turno (p.p.)',
             'dcomp': 'variação do comparecimento do 1º para o 2º turno (p.p.)', 'manual': 'habilitação manual no 2º turno (% dos votos)',
             'tardio': 'votos depois das 17h no 2º turno (% dos votos)', 'enc': 'encerramento, minutos depois das 17h de Brasília',
             'cancel': 'cancelamentos por 100 votos no 2º turno'}


def con():
    c = duckdb.connect()
    c.execute("SET memory_limit='4GB'; SET threads=4")
    return c


def grava(df, nome):
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / nome, **CSV)
    return f'relatorios/verificacoes/varredura_forense/C6/{nome}'


def base(ano):
    return pd.read_parquet(R / 'padroes_2t' / f'base_{ano}.parquet')


def tecnico(pleito):
    """Por seção, do log principal do pacote e do BU: modelo da urna, contingência, habilitação manual, votos tardios, carga."""
    c = con()
    lg = (R / 'varredura_forense' / 'logs' / f'logs_{pleito}.parquet').as_posix()
    bu = (R / 'varredura_forense' / 'bu' / f'secoes_{pleito}.parquet').as_posix()
    d = c.execute(f"""
        WITH p AS (SELECT uf, municipality, zone, section, modelo_urna, contingencia, contingencia_instante, votos_dia, cat_manual, votos_apos_17h,
                          cancelamentos, ligamentos_dia FROM read_parquet('{lg}') WHERE depth = 0 AND papel = 'secao'),
             n AS (SELECT uf, municipality, zone, section, count(*) n_logs, bool_or(contingencia) alguma_contingencia
                   FROM read_parquet('{lg}') GROUP BY ALL),
             b AS (SELECT uf, municipality, zone, section, any_value(data_hora_carga) data_hora_carga, any_value(tipo_arquivo_ds) tipo_arquivo,
                          any_value(tipo_urna_ds) tipo_urna FROM read_parquet('{bu}') WHERE erro IS NULL GROUP BY ALL)
        SELECT p.*, n.n_logs, n.alguma_contingencia, b.data_hora_carga, b.tipo_arquivo, b.tipo_urna
        FROM p JOIN n USING (uf, municipality, zone, section) LEFT JOIN b USING (uf, municipality, zone, section)""").df()
    c.close()
    d = d.drop_duplicates(KEY)
    dia = DIA[pleito]
    d['troca_no_dia'] = d['contingencia'].fillna(False) & d['contingencia_instante'].fillna('').str.startswith(dia)
    d['red'] = d['tipo_arquivo'].eq('votacaoRED')
    v = d['votos_dia'].where(d['votos_dia'] > 0)
    d['manual'] = 100 * d['cat_manual'] / v
    d['tardio'] = 100 * d['votos_apos_17h'] / v
    d['cancel'] = 100 * d['cancelamentos'] / v
    d['antiga'] = d['modelo_urna'].isin(ANTIGAS).astype(float).where(d['modelo_urna'].notna())
    car = pd.to_datetime(d['data_hora_carga'], format='%Y%m%dT%H%M%S', errors='coerce')
    d['dias_antes'] = (pd.to_datetime(dia, format='%d/%m/%Y') - car.dt.normalize()).dt.days
    d['carga_ts'] = car
    return d


def painel(ano):
    """Base de votos do ano + atributos técnicos do 2º turno (sufixo nenhum) e do 1º turno (sufixo _t1)."""
    b = base(ano)
    b['fatia_a'] = 100 * b.t2_A / (b.t2_A + b.t2_B).where((b.t2_A + b.t2_B) > 0)
    b['fatia_a_t1'] = 100 * b.t1_A / (b.t1_A + b.t1_B).where((b.t1_A + b.t1_B) > 0)
    b['swing'] = b['fatia_a'] - b['fatia_a_t1']
    b['dcomp'] = 100 * (b.t2_comp / b.t2_aptos.where(b.t2_aptos > 0) - b.t1_comp / b.t1_aptos.where(b.t1_aptos > 0))
    if 't2_enc_bsb' in b:
        b['enc'] = (b['t2_enc_bsb'] - 1020).clip(-5, 180)
    if f'{ano}-t2' in DIA:
        t2 = tecnico(f'{ano}-t2')
        t1 = tecnico(f'{ano}-t1')[KEY + ['modelo_urna', 'troca_no_dia', 'manual', 'antiga']].rename(
            columns={'modelo_urna': 'modelo_urna_t1', 'troca_no_dia': 'troca_no_dia_t1', 'manual': 'manual_t1', 'antiga': 'antiga_t1'})
        b = b.merge(t2, on=KEY, how='left').merge(t1, on=KEY, how='left')
    b['predio'] = b.groupby(PREDIO, dropna=False, sort=False).ngroup().to_numpy()
    b['zona'] = b.groupby(['uf', 'municipality', 'zone'], dropna=False, sort=False).ngroup().to_numpy()
    return b


def fe_ols(y, X, grupo, cluster=None):
    """Mínimos quadrados com efeito fixo de `grupo` (variáveis centradas no grupo) e erro-padrão agrupado por `cluster`
    (padrão: o próprio grupo). Devolve (coeficientes, erros-padrão, n usado, grupos com variação em X)."""
    y = np.asarray(y, float)
    X = np.asarray(X, float).reshape(len(y), -1)
    grupo = np.asarray(grupo)
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    y, X, grupo = y[ok], X[ok], grupo[ok]
    cl = grupo if cluster is None else np.asarray(cluster)[ok]
    g = pd.factorize(grupo)[0]
    k = g.max() + 1 if len(g) else 0
    if k == 0:
        return np.full(X.shape[1], np.nan), np.full(X.shape[1], np.nan), 0, 0
    cnt = np.bincount(g, minlength=k)
    yd = y - (np.bincount(g, weights=y, minlength=k) / cnt)[g]
    Xd = X - np.column_stack([(np.bincount(g, weights=X[:, j], minlength=k) / cnt)[g] for j in range(X.shape[1])])
    varia = int((np.bincount(g, weights=(np.abs(Xd).sum(axis=1) > 1e-12).astype(float), minlength=k) > 0).sum())
    XtX = Xd.T @ Xd
    if np.linalg.matrix_rank(XtX) < X.shape[1]:
        return np.full(X.shape[1], np.nan), np.full(X.shape[1], np.nan), int(len(y)), varia
    inv = np.linalg.inv(XtX)
    b = inv @ (Xd.T @ yd)
    e = yd - Xd @ b
    c = pd.factorize(cl)[0]
    S = np.column_stack([np.bincount(c, weights=Xd[:, j] * e) for j in range(X.shape[1])])
    V = inv @ (S.T @ S) @ inv
    return b, np.sqrt(np.diag(V)), int(len(y)), varia


def _linha(rot, b, se, n, varia, **extra):
    return {**extra, 'termo': rot, 'coef': float(b), 'ep': float(se), 't': float(b / se) if se and np.isfinite(se) and se > 0 else np.nan,
            'n': n, 'predios_com_variacao': varia}


# ----------------------------------------------------------------------------------------------- C6-03
def c6_03(P):
    """Modelo da urna × desfechos dentro do prédio (referência UE2020), 2º turno de 2022 e de 2026, com placebo cruzado."""
    lin = []
    for ano, outro in ((2022, 2026), (2026, 2022)):
        d = P[ano]
        niveis = [m for m in sorted(d['modelo_urna'].dropna().unique()) if m != 'UE2020']
        X = np.column_stack([(d['modelo_urna'] == m).astype(float).where(d['modelo_urna'].notna()) for m in niveis])
        o = d[KEY].merge(P[outro][KEY + ['fatia_a', 'swing', 'dcomp', 'manual']], on=KEY, how='left', suffixes=('', '_o'))
        for y in DESFECHOS:
            if y not in d:
                continue
            b, se, n, v = fe_ols(d[y], X, d['predio'])
            for j, m in enumerate(niveis):
                lin.append(_linha(f'{m} − UE2020', b[j], se[j], n, v, ano=ano, desfecho=y, tipo='próprio pleito'))
            if y in ('fatia_a', 'swing', 'dcomp', 'manual'):
                b, se, n, v = fe_ols(o[y].to_numpy(), X, d['predio'])
                for j, m in enumerate(niveis):
                    lin.append(_linha(f'{m} − UE2020', b[j], se[j], n, v, ano=ano, desfecho=y, tipo=f'placebo: desfecho de {outro} nas mesmas seções'))
    t = pd.DataFrame(lin)
    arq = [grava(t, 'C6-03_modelo_da_urna_dentro_do_predio.csv')]
    comp = pd.concat([P[a].groupby('modelo_urna').size().rename(a) for a in (2022, 2026)], axis=1).fillna(0).astype(int).reset_index()
    arq.append(grava(comp, 'C6-03_secoes_por_modelo.csv'))
    pr = t[t.tipo == 'próprio pleito']
    res = {f'{r.ano} {r.desfecho} {r.termo}': {'coef': round(r.coef, 3), 'ep': round(r.ep, 3)} for r in pr[pr.desfecho.isin(['swing', 'fatia_a', 'manual'])].itertuples()}
    return {'status': 'feita', 'numeros_chave': {'max_abs_t_resultado': float(pr[pr.desfecho.isin(['swing', 'fatia_a'])].t.abs().max()),
                                                 'max_abs_coef_swing_pp': float(pr[pr.desfecho == 'swing'].coef.abs().max()), 'contrastes': res},
            'arquivos': arq, 'motivo': ''}


# ----------------------------------------------------------------------------------------------- C6-06
def c6_06(B):
    """Número da seção: posto dentro do prédio (0 = menor número, 1 = maior), paridade e seção nova (sem a mesma chave no
    pleito presidencial anterior), contra resultado e processo, com efeito fixo de prédio (posto, paridade) ou de zona (nova)."""
    lin = []
    anos = sorted(B)
    for i, ano in enumerate(anos):
        d = B[ano].copy()
        d['posto'] = d.groupby('predio')['section'].rank(pct=True)
        d['n_predio'] = d.groupby('predio')['section'].transform('size')
        d['par'] = (d['section'] % 2 == 0).astype(float)
        if 't2_manual' in d:
            d['manual_bu'] = 100 * d.t2_manual / d.t2_comp.where(d.t2_comp > 0)
        m = d[d.n_predio >= 3]
        for y in [x for x in ('fatia_a', 'swing', 'dcomp', 'manual_bu', 'enc') if x in d]:
            b, se, n, v = fe_ols(m[y], m[['posto', 'par']], m['predio'])
            lin.append(_linha('posto no prédio (do menor ao maior número)', b[0], se[0], n, v, ano=ano, desfecho=y))
            lin.append(_linha('seção de número par', b[1], se[1], n, v, ano=ano, desfecho=y))
        if i > 0:
            ant = B[anos[i - 1]][KEY].assign(existia=1.0)
            d = d.merge(ant, on=KEY, how='left')
            d['nova'] = d['existia'].isna().astype(float)
            for y in [x for x in ('fatia_a', 'swing', 'dcomp', 'manual_bu') if x in d]:
                b, se, n, v = fe_ols(d[y], d[['nova']], d['zona'], cluster=d['predio'])
                lin.append(_linha(f'seção nova (sem a mesma chave em {anos[i - 1]}), dentro da zona', b[0], se[0], n, v, ano=ano, desfecho=y))
            lin.append({'ano': ano, 'desfecho': 'contagem', 'termo': 'seções novas', 'coef': float(d.nova.sum()), 'ep': np.nan, 't': np.nan,
                        'n': int(len(d)), 'predios_com_variacao': np.nan})
    t = pd.DataFrame(lin)
    arq = [grava(t, 'C6-06_numero_da_secao.csv')]
    p = t[t.termo.str.startswith('posto')]
    return {'status': 'feita', 'numeros_chave': {
        'posto_x_fatia_a_pp': {int(r.ano): round(r.coef, 2) for r in p[p.desfecho == 'fatia_a'].itertuples()},
        'posto_x_swing_pp': {int(r.ano): round(r.coef, 2) for r in p[p.desfecho == 'swing'].itertuples()},
        'paridade_max_abs_t': float(t[t.termo == 'seção de número par'].t.abs().max()),
        'paridade_testes': int((t.termo == 'seção de número par').sum())}, 'arquivos': arq, 'motivo': ''}


# ----------------------------------------------------------------------------------------------- C6-07
def c6_07(P):
    """Calendário da carga (do BU): dias antes do pleito e ordem da carga dentro da zona, com efeito fixo de prédio e de zona;
    carga no próprio dia como grupo à parte; placebo com o desfecho do outro pleito."""
    lin, cont = [], []
    for ano, outro in ((2022, 2026), (2026, 2022)):
        d = P[ano].copy()
        d = d[d['dias_antes'].between(0, 90)]
        d['ordem_zona'] = d.groupby('zona')['carga_ts'].rank(pct=True)
        d['dez_dias'] = d['dias_antes'] / 10
        o = d[KEY].merge(P[outro][KEY + ['fatia_a', 'swing', 'manual']], on=KEY, how='left')
        cont.append({'ano': ano, 'secoes_com_data_de_carga': int(len(d)), 'dias_antes_p50': float(d.dias_antes.median()),
                     'dias_antes_p5': float(d.dias_antes.quantile(0.05)), 'dias_antes_p95': float(d.dias_antes.quantile(0.95)),
                     'carga_no_dia': int((d.dias_antes == 0).sum()), 'carga_na_vespera': int((d.dias_antes == 1).sum())})
        for y in [x for x in DESFECHOS if x in d]:
            for nome, col in (('10 dias a mais entre a carga e o pleito', 'dez_dias'), ('ordem da carga na zona (da primeira à última)', 'ordem_zona')):
                for fe, rot in (('predio', 'dentro do prédio'), ('zona', 'dentro da zona')):
                    b, se, n, v = fe_ols(d[y], d[[col]], d[fe], cluster=d['predio'])
                    lin.append(_linha(nome, b[0], se[0], n, v, ano=ano, desfecho=y, comparacao=rot, tipo='próprio pleito'))
                if y in ('fatia_a', 'swing', 'manual'):
                    b, se, n, v = fe_ols(o[y].to_numpy(), d[[col]], d['predio'])
                    lin.append(_linha(nome, b[0], se[0], n, v, ano=ano, desfecho=y, comparacao='dentro do prédio', tipo=f'placebo: desfecho de {outro}'))
            b, se, n, v = fe_ols(d[y], (d[['dias_antes']] == 0).astype(float), d['zona'], cluster=d['predio'])
            lin.append(_linha('carga no próprio dia do pleito', b[0], se[0], n, v, ano=ano, desfecho=y, comparacao='dentro da zona', tipo='próprio pleito'))
    t = pd.DataFrame(lin)
    arq = [grava(t, 'C6-07_calendario_da_carga.csv'), grava(pd.DataFrame(cont), 'C6-07_calendario_resumo.csv')]
    pr = t[(t.tipo == 'próprio pleito') & (t.comparacao == 'dentro do prédio') & t.desfecho.isin(['swing', 'fatia_a'])]
    return {'status': 'feita', 'numeros_chave': {'resumo': cont, 'max_abs_t_resultado_dentro_do_predio': float(pr.t.abs().max()),
                                                 'max_abs_coef_resultado_pp': float(pr.coef.abs().max())}, 'arquivos': arq, 'motivo': ''}


# ----------------------------------------------------------------------------------------------- C6-08
def residuo_z(d):
    """z da seção: votos de A no 2º turno contra o previsto pela fatia da própria seção no 1º turno mais a mudança comum das
    OUTRAS seções do prédio (prédios com 3 ou mais seções). Sob sorteio binomial sem sobredispersão, variância 1."""
    v2, v1 = d.t2_A + d.t2_B, d.t1_A + d.t1_B
    ok = (v2 > 0) & (v1 > 0)
    g = d['predio'].to_numpy()
    k = g.max() + 1
    s = {c: np.bincount(g, weights=np.where(ok, x, 0.0), minlength=k)[g] for c, x in (('a2', d.t2_A), ('v2', v2), ('a1', d.t1_A), ('v1', v1))}
    n = np.bincount(g, weights=ok.astype(float), minlength=k)[g]
    loo2 = (s['a2'] - d.t2_A) / (s['v2'] - v2).where((s['v2'] - v2) > 0)
    loo1 = (s['a1'] - d.t1_A) / (s['v1'] - v1).where((s['v1'] - v1) > 0)
    q = (d.t1_A / v1.where(v1 > 0) + (loo2 - loo1)).clip(0.01, 0.99)
    z = (d.t2_A - v2 * q) / np.sqrt(v2 * q * (1 - q))
    return z.where(ok & (n >= 3)), v2


def _forma(z):
    z = z[np.isfinite(z)]
    if len(z) < 50:
        return None
    mad = np.median(np.abs(z - np.median(z))) * 1.4826
    zs = (z - np.median(z)) / mad if mad > 0 else z
    from scipy.stats import norm
    return {'secoes': int(len(z)), 'media': float(z.mean()), 'dp': float(z.std()), 'phi_robusto': float(mad ** 2), 'assimetria': float(pd.Series(zs).skew()),
            'curtose_excesso': float(pd.Series(zs).kurt()), 'p01': float(np.quantile(zs, 0.01)), 'p99': float(np.quantile(zs, 0.99)),
            'acima_de_3_dp_robusto_por_10mil': float(1e4 * (np.abs(zs) > 3).mean()), 'esperado_normal_3': float(1e4 * 2 * norm.sf(3)),
            'acima_de_4_dp_robusto_por_10mil': float(1e4 * (np.abs(zs) > 4).mean()), 'esperado_normal_4': float(1e4 * 2 * norm.sf(4))}


def c6_08(B):
    """Forma da distribuição de z por pleito, por UF e por tercil de tamanho; distância KS entre pleitos por UF depois de
    padronizar cada UF pela sua mediana e dispersão robusta (compara a FORMA, não o nível)."""
    from scipy.stats import ks_2samp
    geral, por_uf, por_tam, zs = [], [], [], {}
    for ano, d in B.items():
        z, v2 = residuo_z(d)
        d = d.assign(z=z, v2=v2)
        zs[ano] = d[['uf', 'z']].dropna()
        f = _forma(d.z.to_numpy())
        geral.append({'ano': ano, **f})
        for uf, s in d.groupby('uf'):
            f = _forma(s.z.to_numpy())
            if f:
                por_uf.append({'ano': ano, 'uf': uf, **f})
        d['tercil_tamanho'] = pd.qcut(d.v2.where(d.z.notna()), 3, labels=['pequena', 'média', 'grande'])
        for t, s in d.groupby('tercil_tamanho', observed=True):
            por_tam.append({'ano': ano, 'tercil_tamanho': t, 'validos_p50': float(s.v2.median()), **_forma(s.z.to_numpy())})
    ks = []
    anos = sorted(zs)
    for a, b in [(anos[i], anos[j]) for i in range(len(anos)) for j in range(i + 1, len(anos))]:
        for uf in sorted(set(zs[a].uf) & set(zs[b].uf)):
            x, y = zs[a].loc[zs[a].uf == uf, 'z'].to_numpy(), zs[b].loc[zs[b].uf == uf, 'z'].to_numpy()
            if len(x) < 200 or len(y) < 200:
                continue

            def pad(v):
                m = np.median(np.abs(v - np.median(v))) * 1.4826
                return (v - np.median(v)) / m
            r = ks_2samp(pad(x), pad(y))
            ks.append({'par': f'{a}×{b}', 'uf': uf, 'n_a': len(x), 'n_b': len(y), 'ks_D': float(r.statistic), 'p': float(r.pvalue)})
    ks = pd.DataFrame(ks)
    arq = [grava(pd.DataFrame(geral), 'C6-08_forma_por_pleito.csv'), grava(pd.DataFrame(por_uf), 'C6-08_forma_por_uf.csv'),
           grava(pd.DataFrame(por_tam), 'C6-08_forma_por_tamanho.csv'), grava(ks, 'C6-08_ks_entre_pleitos_por_uf.csv')]
    med = ks.groupby('par')['ks_D'].agg(['median', 'max']).round(4)
    return {'status': 'feita', 'numeros_chave': {
        'phi_robusto': {int(g['ano']): round(g['phi_robusto'], 3) for g in geral},
        'curtose_excesso': {int(g['ano']): round(g['curtose_excesso'], 2) for g in geral},
        'acima_de_4_por_10mil': {int(g['ano']): round(g['acima_de_4_dp_robusto_por_10mil'], 2) for g in geral},
        'ks_D_mediana_por_par': med['median'].to_dict(), 'ks_D_max_por_par': med['max'].to_dict()}, 'arquivos': arq, 'motivo': ''}


# ----------------------------------------------------------------------------------------------- C6-09
VARS9 = ['fatia_a', 'swing', 'dcomp', 'manual', 'tardio', 'enc', 'cancel', 'troca_no_dia']


def _matriz(d, dentro):
    x = d[VARS9].astype(float)
    if dentro:
        x = x - x.groupby(d['predio']).transform('mean')
    return x.rank().corr().to_numpy()                      # Spearman


def c6_09(P, rng):
    """Matriz de correlação de postos entre resultado e processo, 2º turno de 2022 e de 2026, bruta e dentro do prédio; distância
    de Frobenius entre os dois pleitos comparada com a distância entre duas metades de prédios do MESMO pleito (ruído)."""
    lin, dist = [], []
    mats = {}
    for ano in (2022, 2026):
        d = P[ano].dropna(subset=VARS9[:-1]).copy()
        d['troca_no_dia'] = d['troca_no_dia'].astype(float)
        for dentro in (False, True):
            m = _matriz(d, dentro)
            mats[(ano, dentro)] = m
            for i, a in enumerate(VARS9):
                for j, b in enumerate(VARS9):
                    if i < j:
                        lin.append({'ano': ano, 'comparacao': 'dentro do prédio' if dentro else 'bruta', 'var_1': a, 'var_2': b, 'spearman': float(m[i, j])})
            pr = d['predio'].unique()
            ref = []
            for _ in range(10):
                met = rng.random(len(pr)) < 0.5
                a_ = d[d['predio'].isin(pr[met])]
                b_ = d[d['predio'].isin(pr[~met])]
                ref.append(float(np.linalg.norm(_matriz(a_, dentro) - _matriz(b_, dentro))))
            dist.append({'comparacao': 'dentro do prédio' if dentro else 'bruta', 'ano': ano, 'frobenius_entre_metades_media': float(np.mean(ref)),
                         'frobenius_entre_metades_max': float(np.max(ref)), 'secoes': int(len(d))})
    t = pd.DataFrame(lin)
    larg = t.pivot_table(index=['comparacao', 'var_1', 'var_2'], columns='ano', values='spearman').reset_index()
    larg['diferenca_2026_menos_2022'] = larg[2026] - larg[2022]
    dd = pd.DataFrame(dist)
    for dentro, rot in ((False, 'bruta'), (True, 'dentro do prédio')):
        dd.loc[dd.comparacao == rot, 'frobenius_2022_x_2026'] = float(np.linalg.norm(mats[(2022, dentro)] - mats[(2026, dentro)]))
    arq = [grava(larg.sort_values('diferenca_2026_menos_2022', key=np.abs, ascending=False), 'C6-09_correlacoes_2022_x_2026.csv'),
           grava(dd, 'C6-09_distancia_entre_matrizes.csv')]
    dp = larg[larg.comparacao == 'dentro do prédio']
    top = dp.reindex(dp.diferenca_2026_menos_2022.abs().sort_values(ascending=False).index).head(5)
    return {'status': 'feita', 'numeros_chave': {
        'frobenius': {f"{r.comparacao} {int(r.ano)}": {'entre_pleitos': round(r.frobenius_2022_x_2026, 3), 'entre_metades': round(r.frobenius_entre_metades_media, 3)}
                      for r in dd.itertuples()},
        'maiores_mudancas_dentro_do_predio': [{'par': f'{r.var_1} × {r.var_2}', '2022': round(r[2022], 3), '2026': round(r[2026], 3)} for _, r in top.iterrows()]},
        'arquivos': arq, 'motivo': ''}


# ----------------------------------------------------------------------------------------------- C6-10
def c6_10(B):
    """Vínculo de seção entre pleitos presidenciais consecutivos pela chave (UF, município, zona, seção), pelo local de votação
    e pelo eleitorado: mantida (mesmo local, aptos a até 20%), eleitorado alterado, realocada (outro local), nova, extinta.
    Depois, a persistência do desvio da seção em relação ao prédio (fatia de A) por classe de vínculo."""
    anos = sorted(B)
    lin, pers, por_uf = [], [], []
    for a, b in zip(anos[:-1], anos[1:]):
        x = B[a][KEY + ['voting_place', 't2_aptos', 'fatia_a', 'predio']].rename(columns={'voting_place': 'local_a', 't2_aptos': 'aptos_a', 'fatia_a': 'fa_a', 'predio': 'pr_a'})
        y = B[b][KEY + ['voting_place', 't2_aptos', 'fatia_a', 'predio']].rename(columns={'voting_place': 'local_b', 't2_aptos': 'aptos_b', 'fatia_a': 'fa_b', 'predio': 'pr_b'})
        m = x.merge(y, on=KEY, how='outer', indicator=True)
        rel = (m.aptos_b - m.aptos_a).abs() / m.aptos_a.where(m.aptos_a > 0)
        m['vinculo'] = np.select([m._merge == 'left_only', m._merge == 'right_only', m.local_a != m.local_b, rel > 0.20],
                                 ['extinta', 'nova', 'realocada (outro local)', 'mesmo local, eleitorado alterado'], 'mantida')
        g = m.groupby('vinculo').agg(secoes=('section', 'size'), aptos_a=('aptos_a', 'sum'), aptos_b=('aptos_b', 'sum')).reset_index()
        g.insert(0, 'par', f'{a}→{b}')
        g['pct_das_secoes_de_origem'] = 100 * g.secoes / len(x)
        lin.append(g)
        u = m[m._merge != 'right_only'].groupby('uf')['vinculo'].apply(lambda s: 100 * (s == 'mantida').mean()).rename('pct_mantidas').reset_index()
        u.insert(0, 'par', f'{a}→{b}')
        por_uf.append(u)
        # desvio da seção em relação às demais do seu prédio, em cada pleito
        for col, pr in (('fa_a', 'pr_a'), ('fa_b', 'pr_b')):
            m[col + '_dev'] = m[col] - m.groupby(pr)[col].transform('mean')
        for v, s in m[m._merge == 'both'].groupby('vinculo'):
            s = s.dropna(subset=['fa_a_dev', 'fa_b_dev'])
            pers.append({'par': f'{a}→{b}', 'vinculo': v, 'secoes': int(len(s)),
                         'correlacao_do_desvio_secao_menos_predio': float(np.corrcoef(s.fa_a_dev, s.fa_b_dev)[0, 1]) if len(s) > 30 else np.nan})
    t, pu, pe = pd.concat(lin, ignore_index=True), pd.concat(por_uf, ignore_index=True), pd.DataFrame(pers)
    arq = [grava(t, 'C6-10_vinculo_entre_pleitos.csv'), grava(pu, 'C6-10_mantidas_por_uf.csv'), grava(pe, 'C6-10_persistencia_por_vinculo.csv')]
    man = t[t.vinculo == 'mantida']
    return {'status': 'feita', 'numeros_chave': {
        'pct_mantidas': {r.par: round(r.pct_das_secoes_de_origem, 1) for r in man.itertuples()},
        'uf_com_menos_mantidas': {r.par: f'{r.uf} {r.pct_mantidas:.1f}%' for r in pu.loc[pu.groupby('par').pct_mantidas.idxmin()].itertuples()},
        'persistencia': {f'{r.par} {r.vinculo}': round(r.correlacao_do_desvio_secao_menos_predio, 3) for r in pe.dropna().itertuples()}},
        'arquivos': arq, 'motivo': 'o número do local de votação é o do TSE dentro da zona; renumeração de locais entre pleitos apareceria como "realocada"'}


# ----------------------------------------------------------------------------------------------- C6-11
def governador(ano, uf):
    """Votos por seção dos dois finalistas de governador (1º e 2º turno) no BWEB; os finalistas são os dois mais votados do 2º turno."""
    f1, f2 = (R / 'bu' / f'{ano}-t1' / f'{uf}_GOVERNADOR.parquet'), (R / 'bu' / f'{ano}-t2' / f'{uf}_GOVERNADOR.parquet')
    if not (f1.exists() and f2.exists()):
        return None
    c = con()

    def le(f):
        return c.execute(f"""SELECT try_cast(CD_MUNICIPIO AS BIGINT) municipality, try_cast(NR_ZONA AS BIGINT) zone, try_cast(NR_SECAO AS BIGINT) section,
            try_cast(NR_VOTAVEL AS BIGINT) num, sum(try_cast(QT_VOTOS AS BIGINT)) votos
            FROM (SELECT DISTINCT * FROM read_parquet('{f.as_posix()}')) WHERE try_cast(NR_VOTAVEL AS BIGINT) NOT IN (95, 96) GROUP BY ALL""").df()
    t2, t1 = le(f2), le(f1)
    c.close()
    fin = t2.groupby('num').votos.sum().sort_values(ascending=False).head(2).index.tolist()
    if len(fin) < 2:
        return None

    def larga(t, pre):
        w = t[t.num.isin(fin)].pivot_table(index=['municipality', 'zone', 'section'], columns='num', values='votos', aggfunc='sum').fillna(0)
        return w.rename(columns={fin[0]: f'{pre}_A', fin[1]: f'{pre}_B'}).reset_index()
    g = larga(t2, 't2').merge(larga(t1, 't1'), on=['municipality', 'zone', 'section'])
    g.insert(0, 'uf', uf)
    return g


def c6_11(B):
    """Mesma urna, dois cargos: resíduo z de presidente e de governador na mesma seção, nas UFs com 2º turno de governador.
    Um regime técnico da urna afetaria os dois cargos; composição do eleitorado também correlaciona os dois (voto casado), por
    isso o que se mede é se as seções com |z| alto para presidente têm |z| alto para governador além do esperado."""
    lin = []
    for ano in (2014, 2018, 2022):
        d = B[ano]
        zp, _ = residuo_z(d)
        d = d.assign(z_pres=zp)
        for uf in sorted(d.uf.unique()):
            g = governador(ano, uf)
            if g is None:
                continue
            m = d[d.uf == uf][KEY + ['predio', 'z_pres']].merge(g, on=KEY, how='inner')
            zg, _ = residuo_z(m)
            m = m.assign(z_gov=zg).dropna(subset=['z_pres', 'z_gov'])
            if len(m) < 500:
                continue
            a, b = m.z_pres.abs() > 3 * m.z_pres.std(), m.z_gov.abs() > 3 * m.z_gov.std()
            lin.append({'ano': ano, 'uf': uf, 'secoes': int(len(m)), 'correlacao_z': float(np.corrcoef(m.z_pres, m.z_gov)[0, 1]),
                        'correlacao_modulo_z': float(np.corrcoef(m.z_pres.abs(), m.z_gov.abs())[0, 1]),
                        'spearman_z': float(m[['z_pres', 'z_gov']].rank().corr().iloc[0, 1]), 'dp_z_pres': float(m.z_pres.std()), 'dp_z_gov': float(m.z_gov.std()),
                        'extremas_pres': int(a.sum()), 'extremas_gov': int(b.sum()), 'extremas_nos_dois': int((a & b).sum()),
                        'esperado_ao_acaso': float(a.sum() * b.sum() / len(m))})
    t = pd.DataFrame(lin)
    arq = [grava(t, 'C6-11_presidente_x_governador.csv')]
    return {'status': 'feita' if len(t) else 'nao_feita', 'numeros_chave': {
        'uf_pleitos': int(len(t)), 'correlacao_z_min_max': [round(float(t.correlacao_z.min()), 3), round(float(t.correlacao_z.max()), 3)] if len(t) else None,
        'correlacao_modulo_min_max': [round(float(t.correlacao_modulo_z.min()), 3), round(float(t.correlacao_modulo_z.max()), 3)] if len(t) else None,
        'extremas_nos_dois': int(t.extremas_nos_dois.sum()) if len(t) else 0, 'esperado_ao_acaso': round(float(t.esperado_ao_acaso.sum()), 1) if len(t) else 0},
        'arquivos': arq, 'motivo': '2026 fora: sem BWEB de governador do 2º turno no disco; só as 11 UFs com BWEB de governador'}


# ----------------------------------------------------------------------------------------------- C6-12
def c6_12(B, P):
    """Regime por UF: postos das UFs em dispersão do resíduo, cauda, habilitação manual, encerramento tardio e variação do
    comparecimento, entre os quatro pleitos; e a mudança 2022→2026 de cada UF contra a mudança na fração de urnas antigas."""
    lin = []
    for ano, d in B.items():
        z, _ = residuo_z(d)
        d = d.assign(z=z)
        for uf, s in d.groupby('uf'):
            zz = s.z.dropna().to_numpy()
            if len(zz) < 200:
                continue
            mad = np.median(np.abs(zz - np.median(zz))) * 1.4826
            r = {'ano': ano, 'uf': uf, 'secoes': int(len(s)), 'phi_robusto': float(mad ** 2), 'acima_de_4_por_10mil': float(1e4 * (np.abs(zz - np.median(zz)) / mad > 4).mean()),
                 'swing_medio_pp': float((s.swing * (s.t2_A + s.t2_B)).sum() / (s.t2_A + s.t2_B).sum()), 'dcomp_medio_pp': float(s.dcomp.mean())}
            if 't2_manual' in s:
                r['manual_pct'] = float(100 * s.t2_manual.sum() / s.t2_comp.sum())
            if 't2_enc_bsb' in s:
                r['encerradas_apos_17h30_pct'] = float(100 * (s.t2_enc_bsb >= 1050).mean())
            lin.append(r)
    t = pd.DataFrame(lin)
    frota = pd.concat([P[a].groupby('uf')['antiga'].mean().mul(100).rename(f'urnas_antigas_pct_{a}') for a in (2022, 2026)], axis=1).reset_index()
    post = []
    anos = sorted(B)
    for met in ('phi_robusto', 'acima_de_4_por_10mil', 'manual_pct', 'encerradas_apos_17h30_pct', 'dcomp_medio_pp'):
        w = t.pivot(index='uf', columns='ano', values=met) if met in t else None
        if w is None:
            continue
        for a, b in zip(anos[:-1], anos[1:]):
            if a in w and b in w and w[[a, b]].dropna().shape[0] >= 10:
                post.append({'metrica': met, 'par': f'{a}→{b}', 'ufs': int(w[[a, b]].dropna().shape[0]), 'spearman_dos_postos': float(w[[a, b]].dropna().rank().corr().iloc[0, 1])})
    w = t[t.ano.isin([2022, 2026])].pivot(index='uf', columns='ano')
    mud = pd.DataFrame({'uf': w.index})
    for met in ('phi_robusto', 'manual_pct', 'encerradas_apos_17h30_pct', 'acima_de_4_por_10mil'):
        mud[f'd_{met}'] = (w[(met, 2026)] - w[(met, 2022)]).to_numpy()
    mud = mud.merge(frota, on='uf', how='left')
    mud['d_urnas_antigas_pp'] = mud['urnas_antigas_pct_2026'] - mud['urnas_antigas_pct_2022']
    rel = [{'mudanca_2022_2026_em': c_[2:], 'ufs': int(mud[[c_, 'd_urnas_antigas_pp']].dropna().shape[0]),
            'spearman_com_mudanca_na_fracao_de_urnas_antigas': float(mud[[c_, 'd_urnas_antigas_pp']].dropna().rank().corr().iloc[0, 1])} for c_ in mud if c_.startswith('d_') and c_ != 'd_urnas_antigas_pp']
    arq = [grava(t, 'C6-12_metricas_por_uf.csv'), grava(pd.DataFrame(post), 'C6-12_estabilidade_dos_postos.csv'), grava(mud, 'C6-12_mudanca_x_frota.csv'),
           grava(pd.DataFrame(rel), 'C6-12_mudanca_x_frota_correlacao.csv')]
    return {'status': 'feita', 'numeros_chave': {'estabilidade_dos_postos': {f"{r['metrica']} {r['par']}": round(r['spearman_dos_postos'], 3) for r in post},
                                                 'mudanca_x_frota': {r['mudanca_2022_2026_em']: round(r['spearman_com_mudanca_na_fracao_de_urnas_antigas'], 3) for r in rel}},
            'arquivos': arq, 'motivo': ''}


# ----------------------------------------------------------------------------------------------- C6-13
def c6_13(P):
    """Seções com troca de urna no dia (log principal em contingência iniciada no dia) e com boletim emitido por equipamento de
    recuperação (RED), contra as vizinhas do mesmo prédio; por modelo da urna que terminou na seção; placebo no 1º turno."""
    lin, cont = [], []
    for ano in (2022, 2026):
        d = P[ano].copy()
        d['troca'] = d['troca_no_dia'].astype(float).where(d['troca_no_dia'].notna())
        cont.append({'ano': ano, 'secoes': int(len(d)), 'troca_no_dia': int(d.troca_no_dia.fillna(False).sum()), 'red': int(d.red.fillna(False).sum()),
                     'alguma_contingencia_no_pacote': int(d.alguma_contingencia.fillna(False).sum()),
                     'troca_no_dia_pct': float(100 * d.troca_no_dia.fillna(False).mean())})
        for y in [x for x in DESFECHOS if x in d]:
            b, se, n, v = fe_ols(d[y], d[['troca']], d['predio'])
            lin.append(_linha('troca de urna no dia − vizinhas do prédio', b[0], se[0], n, v, ano=ano, desfecho=y, tipo='2º turno'))
            b, se, n, v = fe_ols(d[y], d[['red']].astype(float), d['predio'])
            lin.append(_linha('boletim por RED − vizinhas do prédio', b[0], se[0], n, v, ano=ano, desfecho=y, tipo='2º turno'))
        # placebo: as seções que trocaram de urna no 2º turno, medidas no resultado do 1º turno (antes da troca)
        b, se, n, v = fe_ols(d['fatia_a_t1'], d[['troca']], d['predio'])
        lin.append(_linha('troca de urna no dia − vizinhas do prédio', b[0], se[0], n, v, ano=ano, desfecho='fatia_a_t1', tipo='placebo: fatia de A no 1º turno'))
        for m in sorted(d.loc[d.troca_no_dia.fillna(False), 'modelo_urna'].dropna().unique()):
            x = (d.troca_no_dia.fillna(False) & (d.modelo_urna == m)).astype(float)
            b, se, n, v = fe_ols(d['swing'], x.to_frame(), d['predio'])
            lin.append(_linha(f'troca no dia terminando em {m} − vizinhas', b[0], se[0], n, v, ano=ano, desfecho='swing', tipo='2º turno, por modelo'))
    t = pd.DataFrame(lin)
    arq = [grava(t, 'C6-13_troca_e_red_dentro_do_predio.csv'), grava(pd.DataFrame(cont), 'C6-13_contagens.csv')]
    sw = t[(t.desfecho == 'swing') & (t.tipo == '2º turno')]
    return {'status': 'feita', 'numeros_chave': {'contagens': cont, 'swing': {f'{int(r.ano)} {r.termo}': {'coef_pp': round(r.coef, 3), 'ep': round(r.ep, 3)} for r in sw.itertuples()}},
            'arquivos': arq, 'motivo': '2018 e 2024 fora: sem base de votos por seção com 1º e 2º turno ligada ao log (2018 não tem log; 2024 é municipal)'}


RUN = ['C6-03', 'C6-06', 'C6-07', 'C6-08', 'C6-09', 'C6-10', 'C6-11', 'C6-12', 'C6-13']


def main(ids=None):
    ids = ids or RUN
    rng = np.random.default_rng(SEED)
    B = {a: painel(a) for a in (2014, 2018, 2022, 2026)}
    P = {a: B[a] for a in (2022, 2026)}
    fun = {'C6-03': lambda: c6_03(P), 'C6-06': lambda: c6_06(B), 'C6-07': lambda: c6_07(P), 'C6-08': lambda: c6_08(B), 'C6-09': lambda: c6_09(P, rng),
           'C6-10': lambda: c6_10(B), 'C6-11': lambda: c6_11(B), 'C6-12': lambda: c6_12(B, P), 'C6-13': lambda: c6_13(P)}
    p = OUT / 'C6_resumo.json'
    res = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {'camada': 'C6', 'checagens': {}}
    for i in ids:
        r = fun[i]()
        r['at'] = datetime.now(timezone.utc).isoformat()
        r['origem'] = 'scripts/varredura_forense_c6b.py (29/11/2026, país inteiro)'
        res['checagens'][i] = r
        print(i, r['status'], json.dumps(r['numeros_chave'], ensure_ascii=False, default=float)[:1500], flush=True)
        p.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding='utf-8')


if __name__ == '__main__':
    main([a for a in sys.argv[1:] if a.startswith('C6-')] or None)
