"""Recibo de log local: só é gravado quando tamanho e CRC-32 batem com o índice do zip (dados sintéticos, sem rede)."""
import hashlib
import sys
import zipfile
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
R = pytest.importorskip('recibos_logs_locais')


def _info(name, data):
    i = zipfile.ZipInfo(name)
    i.file_size, i.CRC = len(data), zlib.crc32(data) & 0xFFFFFFFF
    return i


def test_confere_so_grava_quando_bate(tmp_path):
    bom = b'log' * 1000
    (tmp_path / 'a-log.jez').write_bytes(bom)
    (tmp_path / 'b-log.jez').write_bytes(b'lox' * 1000)
    (tmp_path / 'c-log.jez').write_bytes(bom[:-1])
    base = {'source_url': 'u', 'resource_id': 'r', 'http': {}, 'method': R.METODO, 'origem': R.ORIGEM}
    ok = R.confere(_info('a-log.jez', bom), tmp_path / 'a-log.jez', base)
    assert ok['sha256'] == hashlib.sha256(bom).hexdigest() and ok['crc32'] == zlib.crc32(bom) & 0xFFFFFFFF
    assert ok['bytes'] == len(bom) and ok['member'] == 'a-log.jez' and ok['method'] == R.METODO
    assert R.confere(_info('b-log.jez', bom), tmp_path / 'b-log.jez', base) == 'crc'
    assert R.confere(_info('c-log.jez', bom), tmp_path / 'c-log.jez', base) == 'tamanho'
    assert R.confere(_info('d-log.jez', bom), tmp_path / 'd-log.jez', base) == 'faltando'


def test_read_log_variavel_de_ambiente(tmp_path, monkeypatch):
    """AUDITABR_LOG_MERGE=0 devolve só o logd.dat de primeiro nível (leitor de outubro); sem a variável, junta os aninhados."""
    import io
    from auditabr.logs import read_log
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, 'w') as z:
        z.writestr('logd.dat', b'01/01/2026 08:00:00\tINFO\tA\tB\tantiga\n')
    outer = tmp_path / 'o00407-0000100010001.logjez'
    with zipfile.ZipFile(outer, 'w') as z:
        z.writestr('logd.dat', b'01/01/2026 09:00:00\tINFO\tA\tB\tnova\n')
        z.writestr('urna-antiga.logjez', inner.getvalue())
    monkeypatch.setenv('AUDITABR_LOG_MERGE', '0')
    assert read_log(outer) == b'01/01/2026 09:00:00\tINFO\tA\tB\tnova\n'
    assert read_log(outer, merge=False) == read_log(outer)
