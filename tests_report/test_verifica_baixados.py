"""Testes da conferência CRC/tamanho dos arquivos baixados (dados sintéticos, sem rede)."""
import sys
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
V = pytest.importorskip('verifica_baixados')


def _m(name, tipo, data, stem='o1'):
    return {'name': name, 'type': tipo, 'size': len(data), 'crc': zlib.crc32(data) & 0xFFFFFFFF, 'stem': stem}


def test_confere_membros_classifica(tmp_path):
    bom, ruim, curto = b'abc' * 100, b'abd' * 100, b'abc' * 99
    (tmp_path / 'a-log.jez').write_bytes(bom)
    (tmp_path / 'b-log.jez').write_bytes(ruim)
    (tmp_path / 'c-log.jez').write_bytes(curto)
    membros = [_m('a-log.jez', 'log', bom), _m('b-log.jez', 'log', bom), _m('c-log.jez', 'log', bom), _m('d-log.jez', 'log', bom),
               _m('a-bu.dat', 'bu', b'BU1', 'a'), _m('b-bu.dat', 'bu', b'BU2', 'b'), _m('c-bu.dat', 'bu', b'BU3', 'c')]
    locais = {p.name: str(p) for p in tmp_path.iterdir()}
    bus = {'a': [b'BU1'], 'b': [b'BU2', b'BU2']}
    cont, prob = V.confere_membros(membros, locais, bus)
    assert cont == {'ok': 2, 'faltando': 2, 'tamanho': 1, 'crc': 1, 'bu_duplicado': 1}
    assert {p['arquivo']: p['problema'] for p in prob} == {'b-log.jez': 'crc', 'c-log.jez': 'tamanho', 'd-log.jez': 'faltando',
                                                           'b-bu.dat': 'bu_duplicado', 'c-bu.dat': 'faltando'}
    assert V.crc_arquivo(tmp_path / 'a-log.jez') == zlib.crc32(bom) & 0xFFFFFFFF


def test_recibo_local_dispensa_releitura(tmp_path):
    import json
    dado = b'xyz' * 50
    p = tmp_path / 'e-log.jez'
    p.write_bytes(dado)
    m = _m('e-log.jez', 'log', dado)
    (tmp_path / 'e-log.jez.json').write_text(json.dumps({'method': 'LOCAL_FILE_VERIFIED_AGAINST_ZIP_INDEX', 'bytes': len(dado),
                                                         'crc32': m['crc']}), encoding='utf-8')
    assert V.confere_membros([m], {'e-log.jez': str(p)}, {})[0]['ok'] == 1
    (tmp_path / 'e-log.jez.json').write_text(json.dumps({'method': 'OUTRO', 'bytes': len(dado), 'crc32': 0}), encoding='utf-8')
    p.write_bytes(b'abc' * 50)  # recibo de outro método não vale: relê e acusa o CRC
    assert V.confere_membros([m], {'e-log.jez': str(p)}, {})[0]['crc'] == 1
