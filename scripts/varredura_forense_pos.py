"""Varredura forense — tabulação das checagens que dependiam das passadas pesadas (logs e BUs), a partir das bases
consolidadas: research/varredura_forense/logs/logs_<pleito>.parquet (uma linha por logd.dat) e
research/varredura_forense/bu/{resumo_<pleito>.csv, secoes_<pleito>.parquet, confere_*.csv, canais_2026t2.csv}.

Checagens (ids do mapa): C3-04, C3-05, C3-10, C3-12, C3-16, C6-05, C7-08, C8-06, C8-07, C2-02 (logs) e C2-10, C6-04,
C4-06, C7-10, C3-11 (BUs). Aqui só entra o que é contagem direta sobre as bases; onde o mapa pede também um modelo
(comparação dentro do prédio, permutação, decomposição de efeito) o status fica 'parcial' e o motivo diz o que falta.
Nada aqui lê pacote de log nem BU: só os parquets/CSVs das passadas.

Tudo é descritivo: contagem acima de zero não indica irregularidade por si só (sinalização não é acusação).
Saída: relatorios/verificacoes/varredura_forense/POS/ (POS-<id>_*.csv e POS_resumo.json).
Uso: python scripts/varredura_forense_pos.py [C3-10 C7-08 ...]   (sem argumentos roda todas)
"""
import json
import sys
import time
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / 'research' / 'varredura_forense' / 'logs'
BU = ROOT / 'research' / 'varredura_forense' / 'bu'
OUT = ROOT / 'relatorios' / 'verificacoes' / 'varredura_forense' / 'POS'
PLEITOS = ['2022-t1', '2022-t2', '2024-t1', '2024-t2', '2026-t1', '2026-t2']
CSV = dict(sep=';', decimal=',', encoding='utf-8-sig', index=False)
SEC = "papel = 'secao'"
CHAVE = 'uf, municipality, zone, section'


def con():
    c = duckdb.connect()
    c.execute("SET memory_limit='4GB'; SET threads=4")
    return c


def logs(p):
    return f"read_parquet('{(LOGS / f'logs_{p}.parquet').as_posix()}')"


def grava(df, nome):
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / nome, **CSV)
    return (OUT / nome).relative_to(ROOT).as_posix()


def por_pleito(c, sql, pleitos=None):
    """Roda a mesma consulta ({L} = tabela de logs do pleito) em cada pleito e empilha, com a coluna pleito na frente."""
    fr = []
    for p in pleitos or PLEITOS:
        d = c.execute(sql.format(L=logs(p))).df()
        d.insert(0, 'pleito', p)
        fr.append(d)
    return pd.concat(fr, ignore_index=True)


def _dic(df, chave='pleito'):
    return {r[chave]: {k: (None if pd.isna(v) else (v.item() if hasattr(v, 'item') else v)) for k, v in r.items() if k != chave}
            for r in df.to_dict('records')}


# ------------------------------------------------------------------------------------------------ logs
def c3_04(c):
    res = {}
    for p in PLEITOS:
        r = json.loads((LOGS / f'resumo_{p}.json').read_text(encoding='utf-8'))
        res[p] = {k: r.get(k) for k in ('logs', 'secoes', 'secoes_com_log', 'status_bu', 'contingencia', 'papel', 'quarentena', 'log_x_bu')}
    campos = por_pleito(c, f"""SELECT count(*) logs_da_secao, count(carga) com_carga, count(zeresima) com_zeresima, count(abertura) com_abertura,
        count(primeiro_voto) com_primeiro_voto, count(encerramento_confirmado) com_encerramento, count(bu_arquivo) com_bu_gerado,
        count(assinatura_fim) com_assinatura, sum(ligamentos) ligamentos, sum(desligamentos) desligamentos FROM {{L}} WHERE {SEC}""")
    for p, v in _dic(campos).items():
        res[p]['campos_da_linha_do_tempo'] = v
    return {'status': 'feita', 'motivo': 'a própria passada: uma linha por logd.dat com a linha do tempo, para os seis pleitos',
            'numeros_chave': res, 'arquivos': [grava(campos, 'POS-C3-04_campos_da_linha_do_tempo.csv')]}


def c3_05(c):
    d = por_pleito(c, f"""SELECT count(*) logs_com_intervalos,
        quantile_cont(int_min_s, 0.01) min_p1, median(int_min_s) min_p50, quantile_cont(int_p5_s, 0.01) p5_p1, median(int_p5_s) p5_p50,
        median(int_mediana_s) mediana_p50, quantile_cont(int_mediana_s, 0.01) mediana_p1, median(int_cv) cv_p50,
        count(*) FILTER (int_lt30_n > 0) logs_com_intervalo_lt30, sum(int_lt30_n) intervalos_lt30, sum(intervalos) intervalos,
        quantile_cont(seq_max_lt30, 0.99) seq_lt30_p99, max(seq_max_lt30) seq_lt30_max,
        median(ritmo_llr) llr_p50, quantile_cont(ritmo_llr, 0.99) llr_p99, max(ritmo_llr) llr_max,
        count(*) FILTER (pausas_15min_n > 0) logs_com_pausa_15min, quantile_cont(pausa_max_min, 0.99) pausa_max_p99
        FROM {{L}} WHERE {SEC} AND intervalos > 0""")
    d['pct_intervalos_lt30'] = (100 * d.intervalos_lt30 / d.intervalos).round(3)
    return {'status': 'parcial', 'motivo': 'métricas por log tabuladas para os seis pleitos; a comparação dentro do prédio e o limite por '
            'permutação (protocolo das janelas) não foram feitos aqui',
            'numeros_chave': _dic(d.round(3)), 'arquivos': [grava(d, 'POS-C3-05_intervalos_por_pleito.csv')]}


def c3_10(c):
    d = por_pleito(c, f"""SELECT coalesce(modelo_urna, '(sem modelo no log)') modelo_urna, count(*) logs,
        count(*) FILTER (retrocessos > 0) com_retrocesso, sum(retrocessos) retrocessos, max(maior_retrocesso_s) maior_retrocesso_s,
        count(*) FILTER (retrocessos_dia > 0) com_retrocesso_no_dia, max(maior_retrocesso_dia_s) maior_retrocesso_no_dia_s,
        count(*) FILTER (saltos_1h > 0) com_salto_1h, sum(saltos_1h) saltos_1h,
        count(*) FILTER (linhas_outro_dia_apos_abertura > 0) com_linha_de_outro_dia_apos_abertura,
        sum(carimbos_iguais_consecutivos) carimbos_iguais_consecutivos FROM {{L}} WHERE {SEC} GROUP BY 1 ORDER BY 1""")
    tot = d.drop(columns='modelo_urna').groupby('pleito', as_index=False).agg(
        {k: ('max' if k.startswith('maior') else 'sum') for k in d.columns if k not in ('pleito', 'modelo_urna')})
    casos = por_pleito(c, f"""SELECT {CHAVE}, arquivo, depth, modelo_urna, contingencia, retrocessos_dia, maior_retrocesso_dia_s,
        linhas_outro_dia_apos_abertura, votos_dia FROM {{L}}
        WHERE {SEC} AND (retrocessos_dia > 0 OR linhas_outro_dia_apos_abertura > 0) ORDER BY maior_retrocesso_dia_s DESC NULLS LAST""")
    return {'status': 'feita', 'motivo': 'todas as linhas de todos os aplicativos, por log e por modelo de urna, seis pleitos; '
            'retrocesso fora do dia do pleito inclui o acerto de relógio na preparação da urna',
            'numeros_chave': _dic(tot), 'arquivos': [grava(d, 'POS-C3-10_relogio_por_pleito_modelo.csv'),
                                                     grava(casos, 'POS-C3-10_retrocesso_ou_outro_dia_no_dia_do_pleito.csv')]}


def cabecalho(c):
    """C6-05 (extração), C3-12 (modelo e série por seção) e C8-07 (modelo/versão): a mesma tabela serve às três."""
    tab = por_pleito(c, f"""SELECT modelo_urna, versao_aplicacao, versao_uefi, count(*) logs, count(DISTINCT ({CHAVE})) secoes
        FROM {{L}} WHERE {SEC} GROUP BY ALL ORDER BY logs DESC""")
    cob = por_pleito(c, f"""SELECT count(*) logs, count(modelo_urna) com_modelo, count(versao_aplicacao) com_versao, count(versao_uefi) com_uefi,
        count(codigo_carga) com_codigo_carga, count(id_midia_carga) com_midia_carga, count(data_midia_carga) com_data_midia_carga,
        count(serial_impressora) com_serial_impressora, count(serial) com_terceiro_campo, count(DISTINCT serial) terceiro_campo_distintos,
        count(DISTINCT modelo_urna) modelos, count(DISTINCT versao_aplicacao) versoes FROM {{L}} WHERE {SEC}""")
    # série = 3º campo do log; em 2022 ele é igual para quase todas as urnas (não é série) — só 2024 e 2026
    ser = por_pleito(c, f"""WITH s AS (SELECT serial, count(DISTINCT ({CHAVE})) secoes, bool_or(contingencia) cont FROM {{L}}
            WHERE {SEC} AND serial IS NOT NULL GROUP BY 1)
        SELECT count(*) series, count(*) FILTER (secoes > 1) series_em_mais_de_uma_secao,
               count(*) FILTER (secoes > 1 AND NOT cont) sem_marca_de_contingencia, max(secoes) max_secoes FROM s""",
                     [p for p in PLEITOS if not p.startswith('2022')])
    arqs = [grava(tab, 'POS-C6-05_modelo_versao_uefi.csv'), grava(cob, 'POS-C6-05_cobertura_do_cabecalho.csv'),
            grava(ser, 'POS-C3-12_series_em_mais_de_uma_secao.csv')]
    nums = {'cobertura': _dic(cob), 'series_2024_2026': _dic(ser),
            'modelos_por_pleito': {p: g.groupby('modelo_urna', dropna=False).logs.sum().sort_values(ascending=False).to_dict()
                                   for p, g in tab.assign(modelo_urna=tab.modelo_urna.fillna('(sem)')).groupby('pleito')}}
    return {
        'C6-05': {'status': 'feita', 'motivo': 'cabeçalho de cada logd.dat extraído na passada (modelo, versão, UEFI, mídia e código de carga, '
                  'impressora, 3º campo), seis pleitos', 'numeros_chave': nums, 'arquivos': arqs},
        'C3-12': {'status': 'parcial', 'motivo': 'modelo e 3º campo por seção tabulados; em 2022 o 3º campo não é a série; o cruzamento com o '
                  'certificado (cert_cn, cadeia) e a comparação da mesma série entre pleitos não foram feitos aqui',
                  'numeros_chave': {'series_2024_2026': nums['series_2024_2026']}, 'arquivos': arqs[2:]},
        'C8-07': {'status': 'parcial', 'motivo': 'tabela modelo × versão × UEFI por pleito pronta; a decomposição do efeito por modelo/versão '
                  '(técnico × zona, como C8-02) não foi feita aqui', 'numeros_chave': {'modelos_por_pleito': nums['modelos_por_pleito']},
                  'arquivos': arqs[:1]}}


def c3_16(c):
    d = por_pleito(c, f"""SELECT count(*) logs, count(*) FILTER (n_erro > 0) com_linha_erro, sum(n_erro) linhas_erro,
        count(*) FILTER (n_alerta > 0) com_linha_alerta, sum(n_alerta) linhas_alerta,
        count(*) FILTER (erros_votacao_n > 0) com_erro_na_votacao, sum(erros_votacao_n) erros_na_votacao,
        count(*) FILTER (alertas_votacao_n > 0) com_alerta_na_votacao, sum(alertas_votacao_n) alertas_na_votacao,
        count(*) FILTER (voto_nao_registrado > 0) com_voto_nao_registrado, sum(voto_nao_registrado) voto_nao_registrado,
        count(*) FILTER (erro_inesperado_votacao > 0) com_erro_inesperado, sum(erro_inesperado_votacao) erro_inesperado,
        count(*) FILTER (votacao_suspensa > 0) com_votacao_suspensa, count(*) FILTER (chave_desligada > 0) com_chave_desligada,
        count(*) FILTER (bateria_interna > 0) com_bateria_interna, count(*) FILTER (reinicio_pedido > 0) com_reinicio_pedido,
        count(*) FILTER (cancelamentos > 0) com_cancelamento, sum(cancelamentos) cancelamentos FROM {{L}} WHERE {SEC}""")
    return {'status': 'parcial', 'motivo': 'frequência de base por pleito (linhas por nível e mensagens de erro/alerta durante a votação); a '
            'comparação dentro do prédio (CMH) não foi feita aqui; mensagens em research/varredura_forense/logs/catalogo_mensagens_<pleito>.csv',
            'numeros_chave': _dic(d), 'arquivos': [grava(d, 'POS-C3-16_erros_alertas_por_pleito.csv')]}


def c7_08(c):
    res, casos = [], []
    for p in PLEITOS:
        c.execute(f"""CREATE OR REPLACE TEMP TABLE l AS SELECT {CHAVE}, arquivo, depth, papel, logd_sha256, contingencia, votos_dia, linhas
            FROM {logs(p)} WHERE papel IN ('secao', 'outra_secao') AND logd_sha256 IS NOT NULL""")
        c.execute(f"""CREATE OR REPLACE TEMP TABLE h AS SELECT logd_sha256, count(DISTINCT ({CHAVE})) pacotes,
            count(*) FILTER (papel = 'secao') como_secao, count(DISTINCT ({CHAVE})) FILTER (papel = 'secao') secoes_donas,
            count(*) FILTER (papel = 'outra_secao') como_outra FROM l GROUP BY 1""")
        r = c.execute(f"""SELECT (SELECT count(*) FROM l) logs, (SELECT count(*) FROM h) hashes,
            (SELECT count(*) FROM h WHERE pacotes > 1) hashes_em_mais_de_um_pacote,
            (SELECT count(*) FROM h WHERE secoes_donas > 1) mesmo_log_como_log_de_duas_secoes,
            (SELECT count(*) FROM l WHERE papel = 'outra_secao') logs_de_outra_secao,
            (SELECT count(*) FROM l JOIN h USING (logd_sha256) WHERE l.papel = 'outra_secao' AND h.como_secao > 0) outra_secao_com_dona_no_hd,
            (SELECT count(*) FROM (SELECT {CHAVE} FROM l WHERE papel = 'secao' GROUP BY ALL
                                   HAVING count(DISTINCT logd_sha256) > 1 AND NOT bool_or(contingencia))) secoes_com_2_logs_sem_contingencia""").df()
        r.insert(0, 'pleito', p)
        res.append(r)
        k = c.execute(f"""SELECT '{p}' pleito, l.* FROM l JOIN h USING (logd_sha256) WHERE h.secoes_donas > 1 ORDER BY logd_sha256, {CHAVE}""").df()
        casos.append(k)
    res, casos = pd.concat(res, ignore_index=True), pd.concat(casos, ignore_index=True)
    return {'status': 'feita', 'motivo': 'SHA-256 de cada logd.dat (depois da deduplicação por primeira linha) em todos os pacotes dos seis '
            'pleitos; "outra seção" = log de urna que atendeu outra seção embalado no mesmo pacote',
            'numeros_chave': _dic(res), 'arquivos': [grava(res, 'POS-C7-08_hash_de_log_por_pleito.csv'),
                                                     grava(casos, 'POS-C7-08_mesmo_log_em_duas_secoes.csv')]}


def c8_06(c):
    d = por_pleito(c, f"""SELECT count(*) logs, sum(n_atendimentos) atendimentos, sum(tentativas_4_n) atendimentos_com_4_tentativas,
        count(*) FILTER (tentativas_4_n > 0) logs_com_4_tentativas, sum(cat_biometrica) biometrica, sum(cat_manual) manual,
        sum(cat_manual_nao_associado) manual_nao_associado, sum(cat_sem_biometria_total) sem_biometria, sum(cat_nao_classificada) nao_classificada,
        sum(cat_conflito) conflito, sum(cat_sem_inicio) sem_inicio FROM {{L}} WHERE {SEC}""")
    for k in ('atendimentos_com_4_tentativas', 'manual', 'manual_nao_associado', 'sem_biometria', 'nao_classificada'):
        d['pct_' + k] = (100 * d[k] / d.atendimentos).round(3)
    return {'status': 'parcial', 'motivo': 'taxas nacionais por pleito a partir da taxonomia da passada; o excesso por local/zona contra '
            'referência binomial e o cruzamento com a geração da urna não foram feitos aqui',
            'numeros_chave': _dic(d), 'arquivos': [grava(d, 'POS-C8-06_biometria_por_pleito.csv')]}


def c2_02(c):
    fr = []
    for p in ('2026-t1', '2026-t2'):
        b = (BU / f'secoes_{p}.parquet').as_posix()
        fr.append(c.execute(f"""WITH g AS (SELECT {CHAVE}, sum(votos_dia) votos, sum(cat_biometrica) bio, sum(cat_manual) man,
                sum(cat_sem_biometria_total) semb, sum(cat_nao_classificada) nc FROM {logs(p)} WHERE {SEC} GROUP BY ALL),
            b AS (SELECT uf, municipality, zone, section, comparecimento_bu comp, hab_0, hab_1, hab_2 FROM read_parquet('{b}') WHERE erro IS NULL)
            SELECT '{p}' pleito, count(*) secoes_com_log_e_bu, count(*) FILTER (votos = comp) log_igual_bu,
              count(*) FILTER (votos = comp AND hab_2 IS NULL) sem_hab_no_bu,
              count(*) FILTER (votos = comp AND hab_2 IS NULL AND uf = 'ZZ') sem_hab_no_bu_exterior,
              count(*) FILTER (votos = comp AND hab_2 IS NOT NULL) comparaveis,
              count(*) FILTER (votos = comp AND man = hab_2) manual_igual_hab_2,
              count(*) FILTER (votos = comp AND bio = hab_1) biometrica_igual_hab_1,
              count(*) FILTER (votos = comp AND semb = hab_0) sem_biometria_igual_hab_0,
              count(*) FILTER (votos = comp AND man = hab_2 AND bio = hab_1 AND semb = hab_0) as_tres_iguais,
              sum(nc) FILTER (votos = comp) nao_classificadas, sum(man) FILTER (votos = comp) manual_log, sum(hab_2) FILTER (votos = comp) hab_2_bu,
              sum(bio) FILTER (votos = comp) biometrica_log, sum(hab_1) FILTER (votos = comp) hab_1_bu,
              sum(semb) FILTER (votos = comp) sem_biometria_log, sum(hab_0) FILTER (votos = comp) hab_0_bu
            FROM g JOIN b USING ({CHAVE})""").df())
    d = pd.concat(fr, ignore_index=True)
    for k in ('manual_igual_hab_2', 'biometrica_igual_hab_1', 'sem_biometria_igual_hab_0', 'as_tres_iguais'):
        d['pct_' + k] = (100 * d[k] / d.comparaveis).round(3)
    return {'status': 'feita', 'motivo': 'taxonomia de habilitação do log × hab_0/hab_1/hab_2 do BU em todas as seções de 2026 com log = BU e '
            'campos de habilitação no BU (o BU do exterior não traz esses campos); os nomes hab_0/1/2 não estão na especificação pública '
            'do BU (leitura: sem biometria, digital, mesário); as somas incluem as seções sem os campos no BU',
            'numeros_chave': _dic(d), 'arquivos': [grava(d, 'POS-C2-02_taxonomia_log_x_bu.csv')]}


# ------------------------------------------------------------------------------------------------ BUs
def _resumo_bu(p):
    r = pd.read_csv(BU / f'resumo_{p}.csv', sep=';', decimal=',', encoding='utf-8-sig')
    return r[r.uf != 'TOTAL'].reset_index(drop=True)          # a última linha do resumo é a soma das UFs


def c2_10(c):
    linhas, conf = [], []
    for p in PLEITOS:
        r = _resumo_bu(p)
        num = r.select_dtypes('number')
        s = num[[k for k in num.columns if k.startswith(('falhas_', 'na_')) or k in (
            'bus', 'erros', 'secoes_distintas', 'stems_duplicados', 'bu_de_sa', 'comp_cargos_diferentes', 'sem_lista', 'lista_parcial', 'com_extras')]].sum()
        linhas.append({'pleito': p, 'ufs': len(r), **{k: int(v) for k, v in s.items()}})
        for f in sorted(BU.glob(f'confere_{p}_*.csv')):
            x = pd.read_csv(f, sep=';', decimal=',', encoding='utf-8-sig', usecols=['status'])
            conf.append(x.status.value_counts().rename_axis('status').reset_index(name='n').assign(pleito=p, uf=f.stem.split('_')[-1]))
    d = pd.DataFrame(linhas)
    cf = pd.concat(conf, ignore_index=True) if conf else pd.DataFrame(columns=['status', 'n', 'pleito', 'uf'])
    cfp = cf.groupby(['pleito', 'status'], as_index=False).n.sum()
    nums = _dic(d)
    for p, g in cfp.groupby('pleito'):
        nums[p]['bu_x_referencia_por_secao'] = dict(zip(g.status, g.n.astype(int)))
    return {'status': 'feita', 'motivo': 'invariantes estruturais de todos os BUs binários (passada de BUs) e conferência com a referência '
            'por seção (confere_<pleito>_<UF>.csv); "na_" = invariante não aplicável àquele BU; em 2026-t1 a soma do cargo de senador é o '
            'dobro do comparecimento (duas vagas), o que o invariante falhas_cargos_soma conta em quase todas as seções do país',
            'numeros_chave': nums, 'arquivos': [grava(d, 'POS-C2-10_invariantes_por_pleito.csv'), grava(cfp, 'POS-C2-10_bu_x_referencia.csv')]}


def c6_04(c):
    linhas = []
    for p in PLEITOS:
        r = _resumo_bu(p)
        ver = sorted({v.strip() for s in r.versoes.dropna() for v in str(s).split('|') if v.strip()})
        linhas.append({'pleito': p, 'bus': int(r.bus.sum()), **{k: int(r[k].sum()) for k in r.columns if k.startswith('tipo_urna_')},
                       'tipo_arquivo_ne_1': int(r.tipo_arquivo_ne_1.sum()), 'bu_de_sa': int(r.bu_de_sa.sum()),
                       'com_historico_correspondencias': int(r.com_historico_correspondencias.sum()), 'versoes': ' | '.join(ver),
                       'n_versoes': len(ver), 'falhas_trailer_carga': int(r.falhas_trailer_carga.sum()),
                       'falhas_corresp_secao': int(r.falhas_corresp_secao.sum())})
    d = pd.DataFrame(linhas)
    return {'status': 'parcial', 'motivo': 'tipo de urna, versão, número interno, flash de carga, data e código de carga extraídos de todos os BUs '
            '(research/varredura_forense/bu/secoes_<pleito>.parquet); a validação contra NR_URNA_EFETIVADA/DT_CARGA (BWEB) e CEFT não foi feita aqui',
            'numeros_chave': _dic(d), 'arquivos': [grava(d, 'POS-C6-04_identificacao_por_pleito.csv')]}


def canais(c):
    k = pd.read_csv(BU / 'canais_2026t2.csv', sep=';', decimal=',', encoding='utf-8-sig')
    tot = {x: int(k[x].sum()) for x in k.select_dtypes('number').columns if x not in ('segundos', 'limite')}
    b = (BU / 'secoes_2026-t2.parquet').as_posix()
    dup = c.execute(f"""SELECT count(*) bus, count(DISTINCT bu_sha256) hashes, count(*) - count(DISTINCT bu_sha256) repetidos
        FROM read_parquet('{b}') WHERE erro IS NULL""").df().iloc[0].to_dict()
    nums = {'ufs': len(k), **tot, 'dados_abertos_bus': int(dup['bus']), 'dados_abertos_hashes_distintos': int(dup['hashes']),
            'dados_abertos_bu_repetido_em_outra_secao': int(dup['repetidos'])}
    arq = [(BU / 'canais_2026t2.csv').relative_to(ROOT).as_posix(), (BU / 'canais_2026t2_diferentes.csv').relative_to(ROOT).as_posix()]
    nota = ('BU do sistema de resultados × BU dos dados abertos, byte a byte (SHA-256), nas 14 UFs capturadas; a captura do sistema '
            'de resultados em disco é a refeita em novembro (a de 26/10, com seções ainda "Recebida", se perdeu)')
    return {'C4-06': {'status': 'feita', 'motivo': nota, 'numeros_chave': nums, 'arquivos': arq},
            'C7-10': {'status': 'feita', 'motivo': nota + '; o hash do BU contra o manifesto assinado está na integridade (2026-t2: 401.869 ok)',
                      'numeros_chave': nums, 'arquivos': arq}}


def c3_11(c):
    r = _resumo_bu('2026-t2')
    nums = {'ufs': len(r), 'bus': int(r.bus.sum()), 'falhas_cronologia': int(r.falhas_cronologia.sum()), 'na_cronologia': int(r.na_cronologia.sum())}
    return {'status': 'parcial', 'motivo': 'ordem interna do BU (carga, abertura, encerramento, emissão) conferida nas 27 UFs + exterior pela '
            'passada de BUs; a comparação com o recebimento e o hash_time só existe nas 14 UFs do sistema de resultados (C3-15)',
            'numeros_chave': nums, 'arquivos': [(BU / 'resumo_2026-t2.csv').relative_to(ROOT).as_posix()]}


RODA = {'C3-04': c3_04, 'C3-05': c3_05, 'C3-10': c3_10, 'cabecalho': cabecalho, 'C3-16': c3_16, 'C7-08': c7_08, 'C8-06': c8_06, 'C2-02': c2_02,
        'C2-10': c2_10, 'C6-04': c6_04, 'canais': canais, 'C3-11': c3_11}
GRUPO = {'C6-05': 'cabecalho', 'C3-12': 'cabecalho', 'C8-07': 'cabecalho', 'C4-06': 'canais', 'C7-10': 'canais'}


def main():
    pedidos = [GRUPO.get(a, a) for a in sys.argv[1:]] or list(RODA)
    OUT.mkdir(parents=True, exist_ok=True)
    p_res = OUT / 'POS_resumo.json'
    resumo = json.loads(p_res.read_text(encoding='utf-8')) if p_res.exists() else {'camada': 'POS', 'checagens': {}}
    c = con()
    for nome in dict.fromkeys(pedidos):
        t0 = time.monotonic()
        try:
            r = RODA[nome](c)
        except Exception as exc:  # noqa: BLE001
            r = {'status': 'nao_feita', 'motivo': 'erro: ' + repr(exc)[:300], 'numeros_chave': {}, 'arquivos': []}
        saida = r if 'status' not in r else {nome: r}
        for i, v in saida.items():
            v['minutos'] = round((time.monotonic() - t0) / 60, 2)
            v['gerado_em'] = time.strftime('%Y-%m-%dT%H:%M:%S')
            resumo['checagens'][i] = v
            print(i, v['status'], '|', v['motivo'][:110], '|', v['minutos'], 'min', flush=True)
        p_res.write_text(json.dumps(resumo, indent=1, ensure_ascii=False, default=str), encoding='utf-8')


if __name__ == '__main__':
    main()
