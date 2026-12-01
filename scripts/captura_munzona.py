"""Referência oficial por município (presidente): aptos, comparecimento e abstenções do TSE, 2014/2018/2022.

Fonte: dados abertos do TSE, detalhe_votacao_munzona_<ano>.zip, membro nacional (..._BR.csv: presidente por município e zona,
inclusive exterior). Lê o membro por HTTP Range (sem guardar o zip), filtra o cargo presidente (CD_CARGO = 1) e soma por turno e
município. Saída: research/segundo_turno_2026/ref/munzona_<ano>_presidente.parquet (+ .json com URL, membro, CRC, sha256, linhas)
no formato lido por scripts/varredura_forense_c4.py (SG_UF, CD_MUNICIPIO, NM_MUNICIPIO, NR_TURNO, QT_APTOS, QT_COMPARECIMENTO,
QT_ABSTENCOES, QT_ZONAS) e, por zona, munzona_<ano>_presidente_zonas.parquet.
Como repetir: python scripts/captura_munzona.py [anos separados por vírgula]
"""
import hashlib
import io
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from auditabr.acquisition import RemoteZipReader  # noqa: E402

URL = 'https://cdn.tse.jus.br/estatistica/sead/odsele/detalhe_votacao_munzona/detalhe_votacao_munzona_{ano}.zip'
OUT = ROOT / 'research' / 'segundo_turno_2026' / 'ref'
QT = ['QT_APTOS', 'QT_COMPARECIMENTO', 'QT_ABSTENCOES']
CHAVE = ['NR_TURNO', 'SG_UF', 'CD_MUNICIPIO', 'NM_MUNICIPIO']


def agrega(df):
    """Filtra presidente e soma por turno e município (e devolve também a tabela por zona)."""
    df = df.copy()
    if 'CD_CARGO' in df:
        df = df[pd.to_numeric(df.CD_CARGO, errors='coerce') == 1]
    for c in QT:
        df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0).astype('int64')
    zonas = df.groupby(CHAVE + ['NR_ZONA'], as_index=False)[QT].sum()
    mun = df.groupby(CHAVE, as_index=False).agg(**{c: (c, 'sum') for c in QT}, QT_ZONAS=('NR_ZONA', 'nunique'))
    return mun, zonas


def captura(ano):
    url = URL.format(ano=ano)
    with RemoteZipReader(url, budget=1 << 30) as rz, zipfile.ZipFile(rz) as z:
        m = [i for i in z.infolist() if i.filename.upper().endswith('_BR.CSV')]
        if len(m) != 1:
            raise ValueError(f'membro nacional não único em {url}: {[i.filename for i in m]}')
        info = m[0]
        raw = z.read(info)
        headers = dict(rz.headers or {})
    df = pd.read_csv(io.BytesIO(raw), sep=';', encoding='latin-1', dtype=str, keep_default_na=False)
    mun, zonas = agrega(df)
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / f'munzona_{ano}_presidente.parquet'
    mun.to_parquet(dest, index=False)
    zonas.to_parquet(OUT / f'munzona_{ano}_presidente_zonas.parquet', index=False)
    rec = {'at': datetime.now(timezone.utc).isoformat(), 'url': url, 'member': info.filename, 'member_crc32': f'{info.CRC:08x}',
           'member_sha256': hashlib.sha256(raw).hexdigest(), 'last_modified': headers.get('last-modified') or headers.get('Last-Modified'),
           'linhas_membro': int(len(df)), 'rows': int(len(mun)), 'sha256': hashlib.sha256(dest.read_bytes()).hexdigest()}
    dest.with_suffix('.json').write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding='utf-8')
    tot = mun.groupby('NR_TURNO')[QT].sum()
    print(ano, info.filename, 'municípios×turno', len(mun), '| totais por turno:', tot.to_dict('index'), flush=True)
    return rec


def main(anos=None):
    falhas = 0
    for ano in anos or [2014, 2018, 2022]:
        try:
            captura(ano)
        except Exception as exc:
            falhas += 1
            print(ano, 'FALHOU', repr(exc)[:200], flush=True)
    return 1 if falhas else 0


if __name__ == '__main__':
    sys.exit(main([int(x) for x in sys.argv[1].split(',')] if len(sys.argv) > 1 else None))
