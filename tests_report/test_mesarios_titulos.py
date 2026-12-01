"""Extrator de eventos de mesário com título (scripts/mesarios_titulos.py)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import mesarios_titulos as M  # noqa: E402

K = b'k' * 32


def _titulo(seq, uf):
    d = [int(c) for c in seq]
    r = sum(d[i] * (i + 2) for i in range(8)) % 11
    d1 = 0 if r == 10 else 1 if r == 0 and uf in (1, 2) else r
    u = f'{uf:02d}'
    r = (int(u[0]) * 7 + int(u[1]) * 8 + d1 * 9) % 11
    d2 = 0 if r == 10 else 1 if r == 0 and uf in (1, 2) else r
    return f'{seq}{u}{d1}{d2}'


def _log(linhas):
    return '\n'.join(f'25/10/2026 07:{i:02d}:00\tINFO\t67305985\tVOTA\t{m}\tABCDEF0123456789'
                     for i, m in enumerate(linhas)).encode('latin-1')


def test_dv_e_distancia():
    t = _titulo('12345678', 5)
    assert M.dv_valido(t)
    assert not M.dv_valido(t[:-1] + str((int(t[-1]) + 1) % 10))
    assert not M.dv_valido('1234567899' + '00')            # UF 99 não existe
    assert M.distancia('123456', '123465') == 1            # troca de vizinhos conta 1
    assert M.distancia('123456', '123499') == 2
    assert M.distancia('12', '123') is None


def test_eventos_nao_guardam_o_titulo_e_ligam_o_mesmo_numero():
    a, b = _titulo('12345678', 5), _titulo('12345687', 5)
    ev = M.eventos_do_log(_log([
        'Registrando mesários antes da votação',
        f'Pedido de leitura da biometria do mesário {a}',
        f'Mesário {a} não é eleitor da seção',
        f'Mesário {a} registrado',
        f'Mesário {b} registrado',
        'Identificador do eleitor digitado pelo mesário',
        f'Biometria coletada não é do mesário {b} (123456)',
        f'Mesário {a} habilitou o eleitor',
    ]), K)
    assert [e['evento'] for e in ev] == [
        'Pedido de leitura da biometria do mesário #', 'Mesário # não é eleitor da seção', 'Mesário # registrado',
        'Mesário # registrado', 'Biometria coletada não é do mesário # (#)', 'Mesário # habilitou o eleitor']
    assert all(a not in str(e) and b not in str(e) for e in ev)
    assert ev[0]['tid'] == ev[2]['tid'] == ev[5]['tid'] != ev[3]['tid']
    assert {e['fase'] for e in ev} == {'antes'} and {e['titulos_no_log'] for e in ev} == {2}
    # a troca de vizinhos no sequencial muda também os verificadores: a distância conta os três
    assert ev[0]['dist_min_log'] == M.distancia(a, b) <= 4 and ev[4]['pontos'] == 123456 and ev[0]['pontos'] is None
    assert ev[0]['dv_ok'] and ev[0]['uf_titulo'] == 5 and ev[0]['digitos'] == 12
    assert M.eventos_do_log(_log([f'Mesário {a} registrado']), b'z' * 32)[0]['tid'] != ev[0]['tid']   # outra chave, outro id


def test_analise_conta_titulo_repetido_por_alcance(tmp_path, monkeypatch):
    import json

    import mesarios_analise as A
    import pandas as pd
    monkeypatch.setattr(M, 'WORK', tmp_path)

    def ev(uf, mun, zona, sec, hora, evento, tid, dia='25/10/2026'):
        return {'pleito': '2026-t2', 'uf': uf, 'municipality': mun, 'zone': zona, 'section': sec, 'arquivo': 'x', 'depth': 0,
                'papel': 'secao', 'ts': f'{dia} {hora}', 'app': 'VOTA', 'evento': evento, 'fase': 'antes', 'tid': tid, 'digitos': 12,
                'dv_ok': True, 'uf_titulo': 5, 'dist_min_log': 8, 'titulos_no_log': 2, 'pontos': None}
    R, E, H = 'Mesário # registrado', 'Mesário # é eleitor da seção', 'Mesário # habilitou o eleitor'
    rows = [ev('BA', 1, 10, 1, '07:10:00', R, 'aa'), ev('BA', 1, 10, 1, '07:09:59', E, 'aa'),
            ev('BA', 2, 20, 5, '07:10:22', R, 'aa'),                      # mesmo título em outro município, 22 s depois
            ev('BA', 1, 10, 1, '07:11:00', R, 'bb'), ev('BA', 1, 10, 2, '07:30:00', R, 'bb'),   # mesmo município e zona
            ev('AC', 3, 30, 1, '05:10:10', R, 'cc'), ev('BA', 1, 10, 2, '07:10:00', R, 'cc'),   # AC: 2 h atrás de Brasília
            ev('BA', 1, 10, 3, '07:12:00', R, 'dd'), ev('BA', 1, 10, 3, '09:00:00', H, 'dd'),
            ev('BA', 1, 10, 1, '17:02:00', R, 'bb'), ev('BA', 1, 10, 2, '17:02:05', R, 'bb'),   # de novo no encerramento: 5 s
            ev('BA', 1, 10, 3, '09:05:00', H, 'ee'),                                             # habilitou sem registro na seção
            ev('BA', 1, 10, 3, '07:00:00', R, 'ff', dia='04/10/2026')]                           # outro dia: não conta
    pasta = tmp_path / '2026-t2'
    pasta.mkdir()
    pd.DataFrame(rows, columns=M.COLS).to_parquet(pasta / 'part-a.parquet', index=False)
    (pasta / 'part-a.json').write_text(json.dumps({'versao': M.VERSAO, 'pacotes': 6, 'eventos': len(rows), 'falhas': []}))
    r = A.analisa('2026-t2', pasta)
    assert r['secoes_com_registro'] == 5 and r['registros_titulo_secao'] == 7 and r['titulos_distintos'] == 4
    assert r['titulos_em_mais_de_uma_secao'] == 3
    assert r['por_alcance'] == {'mesmo município e zona': 1, 'mesmo município, outra zona': 0, 'mesma UF, outro município': 1,
                                'UFs diferentes': 1}
    assert r['habilitacoes_manuais'] == 2 and r['habilitacoes_por_titulo_sem_registro_na_secao'] == 1
    assert r['registros_de_eleitor_da_secao'] == 1
    rep = pd.read_parquet(tmp_path / 'repetidos_2026-t2.parquet')
    assert sorted(rep[rep.tid == 'aa'].intervalo_min_s.unique()) == [22]
    assert sorted(rep[rep.tid == 'bb'].intervalo_min_s.unique()) == [5]      # conta todos os registros, não só o primeiro
    assert sorted(rep[rep.tid == 'cc'].intervalo_min_s.unique()) == [10]     # 05:10:10 no AC = 07:10:10 em Brasília
    i = r['intervalo_entre_registros_outro_municipio_s']
    assert i['n'] == 2 and i['min'] == 10 and i['ate_60s'] == 2
