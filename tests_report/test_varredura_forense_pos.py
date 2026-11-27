"""Tabulação das checagens dependentes das passadas (scripts/varredura_forense_pos.py), com uma base de logs sintética."""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import varredura_forense_pos as P  # noqa: E402


def _log(sec, sha, papel='secao', cont=False, mun=1, **k):
    base = {'uf': 'BA', 'municipality': mun, 'zone': 10, 'section': sec, 'arquivo': f'p{mun}-{sec}', 'depth': 0, 'papel': papel,
            'logd_sha256': sha, 'contingencia': cont, 'votos_dia': 100, 'linhas': 1000, 'modelo_urna': 'UE2020', 'retrocessos': 0,
            'maior_retrocesso_s': 0, 'retrocessos_dia': 0, 'maior_retrocesso_dia_s': 0, 'saltos_1h': 1,
            'linhas_outro_dia_apos_abertura': 0, 'carimbos_iguais_consecutivos': 5}
    return base | k


def test_hash_de_log_e_relogio(tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'LOGS', tmp_path)
    monkeypatch.setattr(P, 'OUT', tmp_path / 'out')
    monkeypatch.setattr(P, 'ROOT', tmp_path)
    monkeypatch.setattr(P, 'PLEITOS', ['2026-t2'])
    linhas = [
        _log(1, 'aa'), _log(1, 'ab'),                                  # 2 logs distintos, sem marca de contingência
        _log(2, 'bb', cont=True), _log(2, 'bc', cont=True),            # 2 logs, com contingência: não conta
        _log(3, 'cc'), _log(4, 'cc'),                                  # o mesmo log como log de duas seções
        _log(5, 'dd'), _log(6, 'dd', papel='outra_secao'),             # log da seção 5 embalado no pacote da 6 (dona no HD)
        _log(7, 'ee', papel='outra_secao'),                            # de outra seção, sem a dona no HD
        _log(8, 'ff', retrocessos=2, maior_retrocesso_s=900, retrocessos_dia=1, maior_retrocesso_dia_s=30),
        _log(9, 'gg', papel='copia'),                                  # cópia: fora da conta
    ]
    pd.DataFrame(linhas).to_parquet(tmp_path / 'logs_2026-t2.parquet', index=False)
    c = P.con()
    r = P.c7_08(c)['numeros_chave']['2026-t2']
    assert r['logs'] == 10 and r['hashes'] == 8
    assert r['hashes_em_mais_de_um_pacote'] == 2 and r['mesmo_log_como_log_de_duas_secoes'] == 1
    assert r['logs_de_outra_secao'] == 2 and r['outra_secao_com_dona_no_hd'] == 1
    assert r['secoes_com_2_logs_sem_contingencia'] == 1
    casos = pd.read_csv(tmp_path / 'out' / 'POS-C7-08_mesmo_log_em_duas_secoes.csv', sep=';', encoding='utf-8-sig')
    assert sorted(casos.section) == [3, 4]
    t = P.c3_10(c)['numeros_chave']['2026-t2']
    assert t['logs'] == 8 and t['com_retrocesso'] == 1 and t['com_retrocesso_no_dia'] == 1 and t['maior_retrocesso_s'] == 900
    lista = pd.read_csv(tmp_path / 'out' / 'POS-C3-10_retrocesso_ou_outro_dia_no_dia_do_pleito.csv', sep=';', encoding='utf-8-sig')
    assert lista.section.tolist() == [8]
