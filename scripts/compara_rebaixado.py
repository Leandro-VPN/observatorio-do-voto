"""Compara os dados baixados de novo (HD externo, 07/11/2026) com os números registrados antes da falha do disco F:.

Referência: research/varredura_forense/comparacao/baseline_anterior.json (valores tirados dos resultados da varredura e das notas
do projeto, com a fonte de cada um). Cada bloco abaixo só roda se os arquivos novos existirem; o que falta sai como 'pendente'.
Saída: relatorios/verificacoes/rebaixa_2026-11-07/comparacao.csv (bloco, item, antes, agora, diferença, status, observação)
e resumo.md. Como repetir: python scripts/compara_rebaixado.py
"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / 'research'
BASE = R / 'varredura_forense' / 'comparacao' / 'baseline_anterior.json'
OUT = ROOT / 'relatorios' / 'verificacoes' / 'rebaixa_2026-11-07'
CSV = dict(sep=';', decimal=',', encoding='utf-8-sig', index=False)
PLEITOS = ['2022-t1', '2022-t2', '2024-t1', '2024-t2', '2026-t1', '2026-t2']


def linha(bloco, item, antes, agora, obs='', completo=True):
    """Uma linha da comparação; status IGUAL / DIFERENTE / PENDENTE (sem dado novo) / EM_ANDAMENTO (coleta parcial) /
    SEM_REFERENCIA."""
    if agora is None:
        st, dif = 'PENDENTE', None
    elif not completo:
        st, dif = 'EM_ANDAMENTO', None
    elif antes is None:
        st, dif = 'SEM_REFERENCIA', None
    else:
        try:
            dif = float(agora) - float(antes)
            st = 'IGUAL' if dif == 0 else 'DIFERENTE'
        except (TypeError, ValueError):
            dif = None
            st = 'IGUAL' if str(agora) == str(antes) else 'DIFERENTE'
    return dict(bloco=bloco, item=item, antes=antes, agora=agora, diferenca=dif, status=st, observacao=obs)


def inventario(b):
    p = ROOT / 'relatorios' / 'disco' / 'inventario_zips_pais.csv'
    out = []
    if not p.exists():
        return [linha('inventario', 'arquivo', None, None, 'inventario_zips_pais.csv ausente')]
    d = pd.read_csv(p, sep=';', encoding='utf-8-sig')
    ok = d[d.status == 'ok']
    cols = {'urnas': 'urnas', 'bu': 'bu_arquivos', 'log': 'log_arquivos', 'rdv': 'rdv_arquivos', 'assinatura': 'assinatura_arquivos',
            'outros': 'outros_arquivos'}
    for el in PLEITOS:
        o = b['inventario_zips']['por_pleito'][el]
        s = ok[ok.eleicao == el]
        for k, c in cols.items():
            out.append(linha('inventario', f'{el} {k}', o[k], int(s[c].fillna(0).sum())))
        out.append(linha('inventario', f'{el} zip_gb', o['zip_gb'], round(s.zip_bytes.sum() / 1e9, 1)))
    out.append(linha('inventario', 'zips ok', b['inventario_zips']['zips_ok'], int(len(ok))))
    rep = ok[pd.to_datetime(ok.publicado_em, format='%a, %d %b %Y %H:%M:%S GMT') >= '2026-10-30']
    out.append(linha('inventario', 'zips republicados depois de 29/10/2026', 0, int(len(rep)),
                     '; '.join(f'{r.eleicao} {r.uf} ({r.publicado_em})' for r in rep.itertuples())))
    return out


def bu_urna(b):
    out = []
    ref = b['bu_urna_parquet']
    import pyarrow.parquet as pq
    for el in PLEITOS:
        parts = sorted((R / 'bu_urna' / el).glob('*/part-*.parquet'))
        n = sum(pq.read_metadata(p).num_rows for p in parts) if parts else None
        done = len(list((R / 'bu_urna' / el).glob('*/DONE_*')))
        esperado = 26 if el.startswith('2024') else 28
        out.append(linha('bu_urna', f'{el} BUs em parquet', ref[el], n, f'{done} de {esperado} UFs concluídas', completo=done >= esperado))
    return out


def logs_no_hd(b):
    """Conta os arquivos de log gravados por pleito (lista uma pasta por UF, uma vez)."""
    import os
    sys.path.insert(0, str(ROOT / 'scripts'))
    from export_logs_exemplo import pasta_logs
    inv = ROOT / 'relatorios' / 'disco' / 'inventario_zips_pais.csv'
    d = pd.read_csv(inv, sep=';', encoding='utf-8-sig')
    out = []
    for el in PLEITOS:
        tot, falta = 0, []
        for r in d[(d.eleicao == el) & (d.status == 'ok')].itertuples():
            p = pasta_logs(el, r.uf)
            n = 0
            if p.exists():
                with os.scandir(p) as it:
                    n = sum(1 for e in it if e.name.endswith(('.logjez', '-log.jez')))
            tot += n
            if n < (r.log_arquivos or 0):
                falta.append(f'{r.uf} {n}/{int(r.log_arquivos)}')
        out.append(linha('logs', f'{el} logs no HD', b['inventario_zips']['por_pleito'][el]['log'], tot,
                         f'{len(falta)} UFs incompletas: ' + ', '.join(falta[:6]) if falta else 'completo', completo=not falta))
    return out


def munzona(b):
    out = []
    ref = b['totais_oficiais_comparecimento']
    for ano in (2014, 2018, 2022):
        p = R / 'segundo_turno_2026' / 'ref' / f'munzona_{ano}_presidente.parquet'
        if not p.exists():
            out += [linha('munzona', f'{ano}-t{t} comparecimento oficial', ref[f'{ano}-t{t}'], None) for t in (1, 2)]
            continue
        m = pd.read_parquet(p)
        for t in (1, 2):
            s = m[m.NR_TURNO.astype(str) == str(t)]
            out.append(linha('munzona', f'{ano}-t{t} comparecimento oficial', ref[f'{ano}-t{t}'], int(s.QT_COMPARECIMENTO.sum())))
        if ano == 2022:
            out.append(linha('munzona', '2022 municípios×turno', 11502, int(len(m)), 'antes: 5.751 municípios × 2 turnos'))
    return out


def bweb(b):
    out = []
    ref = b['bweb_linhas_candidato_secao']
    alvo = {'2014-t1': ('2014-t1', 'PRESIDENTE'), '2014-t2': ('2014-t2', 'PRESIDENTE'), '2018-t1': ('2018-t1', 'PRESIDENTE'),
            '2018-t2': ('2018-t2', 'PRESIDENTE'), '2022-t1': ('2022-t1', 'PRESIDENTE'), '2022-t2': ('2022-t2', 'PRESIDENTE'),
            '2026-t1_governador': ('2026-t1', 'GOVERNADOR'), '2012-t1_prefeito': ('2012-t1', 'PREFEITO'),
            '2016-t1_prefeito': ('2016-t1', 'PREFEITO'), '2020-t1_prefeito': ('2020-t1', 'PREFEITO'),
            '2024-t1_prefeito': ('2024-t1', 'PREFEITO'), '2024-t2_prefeito': ('2024-t2', 'PREFEITO')}
    SEM_MA = {'2014-t1', '2018-t1', '2022-t1', '2026-t1_governador', '2012-t1_prefeito', '2016-t1_prefeito', '2020-t1_prefeito'}
    import pyarrow.parquet as pq
    for k, (el, cargo) in alvo.items():
        # a referência anterior soma todos os cargos capturados no pleito (presidente + governador em 2014-2022)
        padrao = '*.parquet' if cargo == 'PRESIDENTE' else f'*_{cargo}.parquet'
        fs = sorted((R / 'bu' / el).glob(padrao))
        # a contagem anterior (mapa C1) é de antes de o MA entrar no escopo de governador/prefeito: compara sem esses arquivos
        ma = [f for f in fs if f.name in ('MA_GOVERNADOR.parquet', 'MA_PREFEITO.parquet')] if k in SEM_MA else []
        n = sum(pq.read_metadata(f).num_rows for f in fs if f not in ma) if fs else None
        n_ma = sum(pq.read_metadata(f).num_rows for f in ma)
        out.append(linha('bweb', f'{k} linhas (todos os cargos)' if cargo == 'PRESIDENTE' else f'{k} linhas', ref[k], n,
                         f'{len(fs)} arquivos; sem MA governador/prefeito ({n_ma} linhas, fora da contagem anterior)' if ma
                         else f'{len(fs)} arquivos'))
    for k, f in {'sp_2022_t1_linhas': '2022-t1/SP_PRESIDENTE', 'sp_2022_t2_linhas': '2022-t2/SP_PRESIDENTE',
                 'sp_2014_t1_linhas': '2014-t1/SP_PRESIDENTE', 'sp_2018_t2_linhas': '2018-t2/SP_PRESIDENTE',
                 'sp_2024_t1_prefeito_linhas': '2024-t1/SP_PREFEITO'}.items():
        p = R / 'bu' / f'{f}.parquet'
        out.append(linha('bweb', f'{f} linhas', ref[k], pq.read_metadata(p).num_rows if p.exists() else None))
    votos = b['votos_nacionais_2t']
    nomes = {'2022': {'LULA': '13', 'BOLSONARO': '22'}, '2018': {'HADDAD': '13', 'BOLSONARO': '17'}, '2014': {'DILMA': '13', 'AECIO': '45'}}
    for ano, cands in votos.items():
        if not isinstance(cands, dict):
            continue
        fs = sorted((R / 'bu' / f'{ano}-t2').glob('*_PRESIDENTE.parquet'))
        if not fs:
            out += [linha('bweb', f'{ano}-t2 votos {c}', v, None) for c, v in cands.items()]
            continue
        tot = {}
        for f in fs:
            d = pd.read_parquet(f, columns=['NR_VOTAVEL', 'QT_VOTOS'])
            g = pd.to_numeric(d.QT_VOTOS, errors='coerce').groupby(d.NR_VOTAVEL.astype(str)).sum()
            for nr, v in g.items():
                tot[nr] = tot.get(nr, 0) + int(v)
        for c, v in cands.items():
            out.append(linha('bweb', f'{ano}-t2 votos {c}', v, tot.get(nomes[ano][c])))
    return out


def resultados_2026(b):
    out = []
    ref = b['presidente_2026']
    fs = sorted((R / 'segundo_turno_2026' / 'mun').glob('*.parquet'))
    if not fs:
        return [linha('resultados_2026', 'municípios', ref['municipios'], None)]
    m = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    out.append(linha('resultados_2026', 'municípios', ref['municipios'], int(len(m))))
    out.append(linha('resultados_2026', 'T2 comparecimento 27 UFs (soma municipal)', ref['t2_comparecimento_27uf_mun_todos'],
                     int(m.t2_comparecimento.sum()), 'antes: mun_todos.parquet'))
    out.append(linha('resultados_2026', 'municípios T1 com totais', None, int(m.t1_comparecimento.notna().sum()),
                     'informativo'))
    return out


def main():
    b = json.loads(BASE.read_text(encoding='utf-8'))
    linhas = []
    for f in (inventario, munzona, bweb, resultados_2026, bu_urna, logs_no_hd):
        try:
            linhas += f(b)
        except Exception as exc:  # noqa: BLE001 — um bloco quebrado não esconde os demais
            linhas.append(linha(f.__name__, 'erro', None, None, repr(exc)[:200]))
    d = pd.DataFrame(linhas)
    OUT.mkdir(parents=True, exist_ok=True)
    d.to_csv(OUT / 'comparacao.csv', **CSV)
    cont = d.status.value_counts().to_dict()
    md = ['# Dados baixados de novo × resultados anteriores', '', f'Contagem: {cont}', '']
    for st in ('DIFERENTE', 'PENDENTE', 'SEM_REFERENCIA'):
        sub = d[d.status == st]
        if len(sub):
            md += [f'## {st}', ''] + [f'- {r.bloco} | {r.item}: antes {r.antes}, agora {r.agora} {r.observacao}' for r in sub.itertuples()] + ['']
    (OUT / 'resumo.md').write_text('\n'.join(md), encoding='utf-8')
    print(cont)
    print(d[d.status != 'IGUAL'].to_string(index=False, max_colwidth=90))
    return 0


if __name__ == '__main__':
    sys.exit(main())
