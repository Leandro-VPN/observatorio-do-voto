"""Recibos dos logs de urna já gravados no disco, no mesmo formato dos coletores originais, para que a cadeia antiga
(uf_pipeline.py, mun_logs_pipeline.py, piloto BA) rode como antes sem baixar de novo arquivos idênticos.

Contexto: depois da falha do disco F: (06/11/2026), os logs foram baixados de novo por scripts/baixa_pais.py (07-08/11/2026),
que não grava recibo por arquivo. Os coletores originais (collect_bahia_log_blocks.py, collect_pilot_logs.py) só reaproveitam
um log que tenha recibo <log>.json com o sha256 do arquivo; sem recibo, baixariam tudo de novo (~159 GB nas 11 UFs).

Para cada pleito/UF do escopo original (11 UFs; 2022-t1, 2022-t2, 2024-t1, 2024-t2, 2026-t1), este script:
  1. grava remote-inventory.json na pasta do pleito, se ainda não existir, com a mesma estrutura do prepare() dos pipelines
     (recurso do catálogo CKAN + diretório central do zip lido por HTTP Range);
  2. para cada log do zip, lê o arquivo local, confere tamanho e CRC-32 contra o índice oficial e, só se ambos baterem, grava
     o recibo com os campos dos coletores originais (source_url, resource_id, member, crc32, sha256, bytes, http = cabeçalhos
     do zip) mais method = 'LOCAL_FILE_VERIFIED_AGAINST_ZIP_INDEX' e origem (texto). Arquivo ausente ou divergente fica sem
     recibo: o coletor original o baixa normalmente.
Retomável (recibo existente é mantido). Resumo por lote em research/recibos_logs_locais/<pleito>_<UF>.csv.
Como repetir: python scripts/recibos_logs_locais.py [--pleitos 2022-t1,...] [--ufs SP,...] [--threads 4]
"""
import argparse
import hashlib
import os
import sys
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from auditabr.acquisition import RemoteZipReader  # noqa: E402
from auditabr.catalog import Catalog  # noqa: E402
from auditabr.utils import read_json, utcnow, write_json  # noqa: E402
from export_logs_exemplo import pasta_logs  # noqa: E402

ESCOPO_11 = ['BA', 'SP', 'MG', 'RJ', 'PR', 'RS', 'PE', 'CE', 'PA', 'SC', 'MA']
PLEITOS = ['2022-t1', '2022-t2', '2024-t1', '2024-t2', '2026-t1']
CATALOGO = {2022: ROOT / 'research' / 'bahia-presidente-2022-2026', 2026: ROOT / 'research' / 'bahia-presidente-2022-2026',
            2024: ROOT / 'research' / 'catalogo-municipais'}
INV = ROOT / 'relatorios' / 'disco' / 'inventario_zips_pais.csv'
OUT = ROOT / 'research' / 'recibos_logs_locais'
METODO = 'LOCAL_FILE_VERIFIED_AGAINST_ZIP_INDEX'
ORIGEM = ('arquivo local baixado por scripts/baixa_pais.py em 07-08/11/2026 (HTTP Range sobre o mesmo zip oficial) e conferido '
          'por scripts/recibos_logs_locais.py: tamanho e CRC-32 iguais aos do diretório central do zip; não foi baixado de novo')
LOGS = ('.logjez', '-log.jez')


def recurso(ano, turno, uf, url_inventario):
    res = Catalog(CATALOGO[ano]).resources(ano)
    r = next(r for r in res if '/arqurnatot/' in r['url'] and r['url'].endswith(f'_{ano}_{turno}t_{uf}.zip'))
    if r['url'] != url_inventario:
        raise ValueError(f'catálogo e inventário apontam zips diferentes: {r["url"]} x {url_inventario}')
    return r


def hash_crc(p):
    h, c = hashlib.sha256(), 0
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(4 * 1024 ** 2), b''):
            h.update(b)
            c = zlib.crc32(b, c)
    return h.hexdigest(), c & 0xFFFFFFFF


def confere(info, path, base):
    """Devolve o recibo (dict) se o arquivo local bate com o índice; senão o motivo (str)."""
    if not os.path.exists(path):
        return 'faltando'
    if os.path.getsize(path) != info.file_size:
        return 'tamanho'
    sha, crc = hash_crc(path)
    if crc != info.CRC:
        return 'crc'
    return dict(base, at=utcnow(), member=info.filename, crc32=info.CRC, sha256=sha, bytes=info.file_size)


def um_lote(el, uf, url, threads):
    ano, turno = int(el[:4]), int(el[-1])
    pasta = pasta_logs(el, uf)
    raiz = pasta.parent
    r = recurso(ano, turno, uf, url)
    with RemoteZipReader(url, budget=64 * 1024 ** 2) as remote, zipfile.ZipFile(remote) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        cabecalhos, tamanho = dict(remote.headers), remote.size
    inv = raiz / 'remote-inventory.json'
    if not inv.exists():
        raiz.mkdir(parents=True, exist_ok=True)
        write_json(inv, [{'resource': r, 'container_bytes': tamanho, 'members': [
            {'name': m.filename, 'bytes': m.file_size, 'compressed': m.compress_size} for m in infos]}])
    elif read_json(inv)[0]['container_bytes'] != tamanho:
        raise ValueError(f'{inv}: tamanho do zip mudou desde o inventário gravado')
    base = {'source_url': url, 'resource_id': r['id'], 'http': cabecalhos, 'method': METODO, 'origem': ORIGEM}
    logs = [i for i in infos if i.filename.lower().endswith(LOGS)]
    cont = {'ja_tinha': 0, 'gravado': 0, 'faltando': 0, 'tamanho': 0, 'crc': 0}

    def job(info):
        path = pasta / info.filename
        rec = path.with_suffix(path.suffix + '.json')
        if rec.exists():
            return 'ja_tinha'
        res = confere(info, path, base)
        if isinstance(res, str):
            return res
        write_json(rec, res)
        return 'gravado'

    with ThreadPoolExecutor(threads) as ex:
        for st in ex.map(job, logs):
            cont[st] += 1
    return dict(eleicao=el, uf=uf, logs_no_zip=len(logs), **cont)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pleitos', default=','.join(PLEITOS))
    ap.add_argument('--ufs', default=','.join(ESCOPO_11))
    ap.add_argument('--threads', type=int, default=4)
    a = ap.parse_args()
    d = pd.read_csv(INV, sep=';', encoding='utf-8-sig')
    d = d[(d.status == 'ok') & d.eleicao.isin(a.pleitos.split(',')) & d.uf.isin(a.ufs.split(',')) & (d.urnas.fillna(0) > 0)]
    OUT.mkdir(parents=True, exist_ok=True)
    for r in d.itertuples():
        c = OUT / f'{r.eleicao}_{r.uf}.csv'
        if c.exists():
            continue
        res = um_lote(r.eleicao, r.uf, r.url, a.threads)
        pd.DataFrame([res]).to_csv(c, sep=';', encoding='utf-8-sig', index=False)
        print(res, flush=True)
    t = pd.concat([pd.read_csv(p, sep=';', encoding='utf-8-sig') for p in sorted(OUT.glob('*.csv'))], ignore_index=True)
    print('TOTAL', t.drop(columns=['eleicao', 'uf']).sum().to_dict(), '| lotes', len(t))
    return 0


if __name__ == '__main__':
    sys.exit(main())
