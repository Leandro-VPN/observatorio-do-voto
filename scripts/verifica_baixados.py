"""Confere os arquivos de urna gravados no HD contra o índice oficial de cada zip do TSE (CRC-32 e tamanho).

Para cada pleito/UF do inventário (relatorios/disco/inventario_zips_pais.csv), lê só o diretório central do zip (HTTP Range) e
compara cada membro de log, assinatura e BU com o que está no disco: arquivo de log/assinatura na pasta do projeto
(export_logs_exemplo.pasta_logs, research/assinaturas/<pleito>/<UF>/) e BU em research/bu_urna/<pleito>/<UF>/part-*.parquet.
Pega arquivo truncado ou zerado por desligamento abrupto, cópia faltante e BU duplicado. Retomável por lote (cache CSV).
Saída: relatorios/disco/verificacao_baixados.csv (um lote por linha) e verificacao_baixados_problemas.csv (um arquivo por linha).
Como repetir: python scripts/verifica_baixados.py [--pleitos 2026-t2,...] [--ufs SP,...]
"""
import argparse
import json
import os
import sys
import zlib
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from baixa_pais import indice, tipos_completo  # noqa: E402
from export_logs_exemplo import pasta_logs  # noqa: E402

INV = ROOT / 'relatorios' / 'disco' / 'inventario_zips_pais.csv'
OUT = ROOT / 'relatorios' / 'disco'
CACHE = ROOT / 'research' / 'verificacao_baixados'
CSV = dict(sep=';', encoding='utf-8-sig', index=False)


def crc_arquivo(p):
    c = 0
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(4 * 1024 ** 2), b''):
            c = zlib.crc32(b, c)
    return c & 0xFFFFFFFF


def recibo_local(p):
    """Recibo gravado por recibos_logs_locais.py ao lado do log (só esse método é aceito como conferência já feita)."""
    r = p + '.json' if isinstance(p, str) else str(p) + '.json'
    if not os.path.exists(r):
        return None
    try:
        with open(r, encoding='utf-8') as f:
            j = json.load(f)
    except (OSError, ValueError):
        return None
    return j if j.get('method') == 'LOCAL_FILE_VERIFIED_AGAINST_ZIP_INDEX' else None


def confere_membros(membros, locais, bus):
    """membros: dicts do índice (name, type, size, crc, stem). locais: {nome: caminho} dos arquivos no disco.
    bus: {stem: [bytes do BU, ...]} lidos dos parquets. Devolve (contagens, problemas)."""
    cont = {'ok': 0, 'faltando': 0, 'tamanho': 0, 'crc': 0, 'bu_duplicado': 0}
    prob = []
    for m in membros:
        if m['type'] == 'bu':
            lst = bus.get(m['stem'], [])
            if not lst:
                st = 'faltando'
            elif len(lst) > 1:
                st = 'bu_duplicado'
            elif len(lst[0]) != m['size']:
                st = 'tamanho'
            elif (zlib.crc32(lst[0]) & 0xFFFFFFFF) != m['crc']:
                st = 'crc'
            else:
                st = 'ok'
        else:
            p = locais.get(m['name'])
            rec = recibo_local(p) if p is not None else None
            if p is None:
                st = 'faltando'
            elif rec and rec.get('bytes') == m['size'] and rec.get('crc32') == m['crc'] and os.path.getsize(p) == m['size']:
                st = 'ok'  # já conferido byte a byte por recibos_logs_locais.py (CRC-32 e tamanho do mesmo índice)
            elif os.path.getsize(p) != m['size']:
                st = 'tamanho'
            elif crc_arquivo(p) != m['crc']:
                st = 'crc'
            else:
                st = 'ok'
        cont[st] += 1
        if st != 'ok':
            prob.append({'arquivo': m['name'], 'tipo': m['type'], 'problema': st})
    return cont, prob


def um_lote(el, uf, url, assinatura):
    size, ulist = indice(url, tipos_completo(el, uf, assinatura))
    membros = [dict(m, stem=u['stem']) for u in ulist for m in u['members']]
    locais = {}
    for pasta in (pasta_logs(el, uf), ROOT / 'research' / 'assinaturas' / el / uf):
        if pasta.exists():
            with os.scandir(pasta) as it:
                locais.update({e.name: e.path for e in it if e.is_file()})
    bus = {}
    for p in sorted((ROOT / 'research' / 'bu_urna' / el / uf).glob('part-*.parquet')):
        d = pd.read_parquet(p, columns=['stem', 'bu_raw'])
        for s, b in zip(d.stem, d.bu_raw):
            bus.setdefault(s, []).append(b)
        del d
    cont, prob = confere_membros(membros, locais, bus)
    return cont, prob


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pleitos', default='')
    ap.add_argument('--ufs', default='')
    ap.add_argument('--assinatura', choices=['todas', 'como_antes', 'nenhuma'], default='como_antes')
    a = ap.parse_args()
    d = pd.read_csv(INV, sep=';', encoding='utf-8-sig')
    d = d[d.status == 'ok']
    if a.pleitos:
        d = d[d.eleicao.isin(a.pleitos.split(','))]
    if a.ufs:
        d = d[d.uf.isin(a.ufs.split(','))]
    CACHE.mkdir(parents=True, exist_ok=True)
    for r in d.itertuples():
        c = CACHE / f'{r.eleicao}_{r.uf}.csv'
        if c.exists():
            continue
        if not (ROOT / 'research' / 'bu_urna' / r.eleicao / r.uf / 'DONE_completo').exists():
            print(r.eleicao, r.uf, 'lote ainda não concluído no download; pulado', flush=True)
            continue
        cont, prob = um_lote(r.eleicao, r.uf, r.url, a.assinatura)
        pd.DataFrame([dict(eleicao=r.eleicao, uf=r.uf, **cont)]).to_csv(c, **CSV)
        if prob:
            pd.DataFrame(prob).assign(eleicao=r.eleicao, uf=r.uf).to_csv(CACHE / f'{r.eleicao}_{r.uf}_problemas.csv', **CSV)
        print(r.eleicao, r.uf, cont, flush=True)
    res = [pd.read_csv(p, sep=';', encoding='utf-8-sig') for p in sorted(CACHE.glob('*.csv')) if not p.stem.endswith('_problemas')]
    if res:
        t = pd.concat(res, ignore_index=True)
        t.to_csv(OUT / 'verificacao_baixados.csv', **CSV)
        probs = [pd.read_csv(p, sep=';', encoding='utf-8-sig') for p in sorted(CACHE.glob('*_problemas.csv'))]
        pd.concat(probs, ignore_index=True).to_csv(OUT / 'verificacao_baixados_problemas.csv', **CSV) if probs else None
        print('TOTAL', t[['ok', 'faltando', 'tamanho', 'crc', 'bu_duplicado']].sum().to_dict(), '| lotes', len(t))
    return 0


if __name__ == '__main__':
    sys.exit(main())
