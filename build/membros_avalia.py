"""Compara a regra antiga e a nova de papel dos membros (membros_da_secao) contra o comparecimento do BU, a partir de
build/membros_declarados_<pleito>.parquet. Uso: python build/membros_avalia.py <pleito> [...]"""
import json
import sys
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
W = ROOT / 'research' / 'varredura_forense' / 'logs'
CH = ['uf', 'municipality', 'zone', 'section']


def antiga(ms, hint):
    declared = {s for m in ms if m['depth'] == 0 for s in m['secs']} - {0}
    section = next(iter(declared)) if len(declared) == 1 else hint
    return _papeis(ms, section, lambda secs, sec: bool(secs) and sec not in secs and 0 not in secs)


def nova(ms, hint):
    # a seção do nome do arquivo vale sempre que algum log do pacote a declara; "0000" não conta como declaração
    declarada_por_alguem = any(hint in m['secs'] for m in ms)
    declared = {s for m in ms if m['depth'] == 0 for s in m['secs']} - {0}
    section = hint if (hint is not None and declarada_por_alguem) else (next(iter(declared)) if len(declared) == 1 else hint)
    return _papeis(ms, section, lambda secs, sec: bool(set(secs) - {0}) and sec not in secs)


def _papeis(ms, section, outra):
    best, score, papel = {}, {}, []
    for i, m in enumerate(ms):
        if section is not None and outra(m['secs'], section):
            papel.append('outra_secao')
            continue
        papel.append('copia')
        s = (m['votos_dia'], m['bytes'])
        if m['primeira'] not in best or s > score[m['primeira']]:
            best[m['primeira']], score[m['primeira']] = i, s
    for i in best.values():
        papel[i] = 'secao'
    return papel


def main(pleito):
    con = duckdb.connect()
    d = pd.read_parquet(ROOT / 'build' / f'membros_declarados_{pleito}.parquet')
    print(pleito, 'erros de leitura:', int(d.erro.notna().sum()))
    d = d[d.erro.isna()].copy()
    d['secs'] = d.secoes.map(json.loads)
    chave = con.execute(f"""SELECT DISTINCT caminho, uf, municipality, zone, section FROM read_parquet('{(W / f'logs_{pleito}.parquet').as_posix()}')""").df()
    sec = pd.read_parquet(W / f'secoes_{pleito}.parquet', columns=CH + ['bu_comparecimento', 'votos_dia', 'status_bu'])
    chave = chave.merge(sec, on=CH, how='left').set_index('caminho')
    rows = []
    for cam, g in d.sort_values('idx').groupby('caminho', sort=False):
        ms = g.to_dict('records')
        k = chave.loc[cam]
        hint = int(k.section)
        pa, pn = antiga(ms, hint), nova(ms, hint)
        va = sum(m['votos_dia'] for m, p in zip(ms, pa) if p == 'secao')
        vn = sum(m['votos_dia'] for m, p in zip(ms, pn) if p == 'secao')
        rows.append({'caminho': cam, 'uf': k.uf, 'municipality': k.municipality, 'zone': k.zone, 'section': hint, 'bu': k.bu_comparecimento,
                     'votos_base': k.votos_dia, 'votos_antiga': va, 'votos_nova': vn, 'muda': pa != pn,
                     'papeis_antiga': '|'.join(pa), 'papeis_nova': '|'.join(pn),
                     'declaradas': ' / '.join(f"d{m['depth']}:{m['secs']}:{m['votos_dia']}" for m in ms)})
    r = pd.DataFrame(rows)
    r.to_csv(ROOT / 'build' / f'membros_avalia_{pleito}.csv', sep=';', index=False, encoding='utf-8-sig')
    tem = r.bu.notna()
    print(' pacotes', len(r), '| regra antiga reproduz a base:', int((r.votos_antiga == r.votos_base).sum()), '| mudam de papel:', int(r.muda.sum()),
          '| mudam de votos:', int((r.votos_antiga != r.votos_nova).sum()))
    print(' com BU:', int(tem.sum()), '| antiga = BU:', int((r.votos_antiga == r.bu)[tem].sum()), '| nova = BU:', int((r.votos_nova == r.bu)[tem].sum()))
    m = r[tem & (r.votos_antiga != r.votos_nova)]
    print(' entre as que mudam de votos: antiga certa e nova errada', int(((m.votos_antiga == m.bu) & (m.votos_nova != m.bu)).sum()),
          '| antiga errada e nova certa', int(((m.votos_antiga != m.bu) & (m.votos_nova == m.bu)).sum()),
          '| as duas erradas', int(((m.votos_antiga != m.bu) & (m.votos_nova != m.bu)).sum()))
    pd.set_option('display.width', 250, 'display.max_colwidth', 110)
    print(m[['uf', 'municipality', 'zone', 'section', 'bu', 'votos_antiga', 'votos_nova', 'declaradas']].head(40).to_string())


if __name__ == '__main__':
    for pl in sys.argv[1:]:
        main(pl)
