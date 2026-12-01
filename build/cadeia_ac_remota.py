"""Cadeia de certificados das urnas conferidas em streaming (sem arquivo de assinatura no HD): lê do zip oficial do TSE, por
HTTP Range, UM arquivo de assinatura (.vscmr / -vota.vsc) por certificado distinto que ainda não foi conferido.

Por quê: build/cadeia_ac_local.py só alcança as urnas com assinatura gravada no HD (2º turno de 2026 e as UFs fora da
conferência de integridade). As 11 UFs de 2022-t1 a 2026-t1 (1.572.243 urnas, 571.825 certificados distintos) foram lidas
direto do zip, e o resultado guardou só o SHA-256 do certificado. A validade da cadeia depende só do conteúdo do
certificado; por isso basta reler um arquivo por certificado e conferir que o SHA-256 é o mesmo que a integridade leu.

  cadeia_ac_remota.py [--threads 8]   -> build/cadeia_ac/remota_<raiz>_<n>.parquet (retomável: pula certificado já conferido)
Rede: só leitura, com espera crescente em caso de erro; muitos erros seguidos interrompem (não contorna bloqueio)."""
import json
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import integridade_check as C  # noqa: E402
import integridade_lib as I  # noqa: E402

from auditabr.acquisition import RemoteZipReader  # noqa: E402

RES = ROOT / 'research' / 'integridade' / 'resultado'
OUT = ROOT / 'build' / 'cadeia_ac'
COLS = ['pleito', 'uf', 'urna', 'cert_sha256', 'cadeia_ac', 'cadeia_ok', 'erro']
LOTE = 20000
_tl = threading.local()
_seguidos = 0
_trava = threading.Lock()


def _le(url, ini, fim):
    global _seguidos
    for tent in range(5):
        try:
            r = getattr(_tl, 'r', None)
            if r is None or _tl.pedido != url:
                r = _tl.r = RemoteZipReader(url, budget=1 << 42)
                _tl.pedido = url
            r.seek(ini)
            b = r.read(fim - ini)
            with _trava:
                _seguidos = 0
            return b
        except Exception as exc:  # noqa: BLE001
            _tl.r = None
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (401, 403, 429):
                raise SystemExit(f'servidor recusou ({exc.response.status_code}): interrompido, sem contornar') from None
            with _trava:
                _seguidos += 1
                if _seguidos > 200:
                    raise SystemExit('muitos erros de rede seguidos: interrompido (rodar de novo retoma)') from None
            if tent == 4:
                raise
            time.sleep(5 * 2 ** tent)


def _um(job):
    url, size, lab, stem, esperado, m = job
    row = {'pleito': lab, 'uf': '', 'urna': stem, 'cert_sha256': None, 'cadeia_ac': None, 'cadeia_ok': None, 'erro': None}
    try:
        blk = _le(url, m['offset'], min(size, m['offset'] + m['csize'] + 1024))
        der = I._find_cert_der(C._member_bytes(blk, m['offset'], m))
        if der is None:
            row['erro'] = 'sem certificado'
        else:
            cert = I.load_cert(der)
            if cert.sha256 != esperado:
                row['erro'] = 'certificado diferente do lido na integridade: ' + cert.sha256[:16]
            else:
                row['cert_sha256'] = cert.sha256
                row['cadeia_ac'], row['cadeia_ok'] = I.verify_chain(cert)
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        row['erro'] = repr(exc)[:160]
    return row, m['csize']


def _feitos():
    s = set()
    for p in OUT.glob('*.parquet'):
        d = pd.read_parquet(p, columns=['cert_sha256', 'cadeia_ok'])
        s |= set(d.cert_sha256[d.cert_sha256.notna() & d.cadeia_ok.notna()])
    return s


def _grava(lab, rows):
    n = len(list(OUT.glob(f'remota_{lab}_*.parquet')))
    tmp = OUT / f'remota_{lab}_{n:03d}.tmp'
    pd.DataFrame(rows, columns=COLS).astype({'cadeia_ok': 'boolean'}).to_parquet(tmp, index=False)
    tmp.replace(OUT / f'remota_{lab}_{n:03d}.parquet')


def _diretorio(url):
    """Diretório central do zip: tamanho e membro de assinatura de cada urna. Erro do servidor (5xx) ou de transporte: espera
    e tenta de novo; recusa (403/429) ou outro erro: para."""
    for tent in range(7):
        try:
            with RemoteZipReader(url, budget=256 * 1024 ** 2) as rz, zipfile.ZipFile(rz) as z:
                man = {}
                for i in z.infolist():
                    m = C.MEMBER.match(i.filename)
                    if m and C.TYPE[m.group('a') or m.group('b')] == 'man' and Path(i.filename).name == i.filename:
                        man[m.group('stem')] = {'name': i.filename, 'offset': i.header_offset, 'csize': i.compress_size,
                                                'size': i.file_size, 'crc': i.CRC, 'method': i.compress_type}
                return rz.size, man
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code < 500 or tent == 6:
                raise
            espera = 30 * 2 ** tent
            print('   servidor respondeu', exc.response.status_code, '| nova tentativa em', espera, 's', flush=True)
        except httpx.TransportError as exc:
            if tent == 6:
                raise
            espera = 30 * 2 ** tent
            print('   erro de transporte', repr(exc)[:80], '| nova tentativa em', espera, 's', flush=True)
        time.sleep(espera)


def raiz(root, feitos, threads):
    lab = C.label_of(root)
    partes = sorted((RES / lab).glob('part-*.parquet'))
    if not partes:
        print(lab, 'sem resultado de integridade: pulada', flush=True)
        return 0
    res = pd.concat([pd.read_parquet(p, columns=['urna', 'cert_sha256']) for p in partes], ignore_index=True)
    falta = res[res.cert_sha256.notna() & ~res.cert_sha256.isin(feitos)].drop_duplicates('cert_sha256')
    print(lab, 'urnas', len(res), '| certificados a ler', len(falta), flush=True)
    if falta.empty:
        return 0
    e = C.zip_entry(root)
    url = e['resource']['url']
    size, man = _diretorio(url)
    jobs = sorted(((url, size, lab, r.urna, r.cert_sha256, man[r.urna]) for r in falta.itertuples() if r.urna in man),
                  key=lambda j: j[5]['offset'])
    sem = len(falta) - len(jobs)
    t0, rows, nb, ok, err = time.monotonic(), [], 0, 0, 0
    with ThreadPoolExecutor(threads) as ex:
        for k, (row, n) in enumerate(ex.map(_um, jobs), 1):
            rows.append(row)
            nb += n
            if row['cadeia_ok'] is not None:
                feitos.add(row['cert_sha256'])
                ok += bool(row['cadeia_ok'])
            err += row['erro'] is not None
            if len(rows) >= LOTE:
                _grava(lab, rows)
                rows = []
            if k % 5000 == 0 or k == len(jobs):
                el = time.monotonic() - t0
                print(lab, f'{k}/{len(jobs)}', f'{nb / 1e6:.0f} MB', f'{k / max(el, 1):.0f} por s', f'{el / 60:.1f} min',
                      'cadeia ok', ok, 'erros', err, flush=True)
    if rows:
        _grava(lab, rows)
    print(lab, 'CONCLUIDA | lidos', len(jobs), '| cadeia ok', ok, '| erros', err, '| sem assinatura no zip', sem, flush=True)
    return err + sem


def main():
    threads = int(sys.argv[sys.argv.index('--threads') + 1]) if '--threads' in sys.argv else 8
    assert len(I.ac_certs()) == 3, 'faltam os certificados das ACs em research/integridade/ac'
    OUT.mkdir(parents=True, exist_ok=True)
    feitos = _feitos()
    print('certificados já conferidos:', len(feitos), flush=True)
    roots = (ROOT / 'build' / 'integridade_roots.txt').read_text(encoding='utf-8').split()
    so = sys.argv[sys.argv.index('--so') + 1].split(',') if '--so' in sys.argv else None      # teste: só estas raízes
    # 2026-t1 por último: muitas dessas urnas voltam no 2º turno, cujo arquivo de assinatura está no HD (cadeia_ac_local);
    # relendo o que já foi conferido antes de cada raiz, a rede só busca o que o HD não tem
    roots.sort(key=lambda r: r.endswith('2026-t1'))
    pend = 0
    for r in roots:
        if so is None or C.label_of(ROOT / r) in so:
            feitos |= _feitos()
            pend += raiz(ROOT / r, feitos, threads)
    if so:
        return
    (OUT / 'remota.DONE').write_text(json.dumps({'certificados': len(feitos), 'pendencias': pend,
                                                 'concluido': time.strftime('%Y-%m-%d %H:%M:%S')}), encoding='utf-8')
    print(json.dumps({'certificados_conferidos': len(feitos), 'pendencias': pend}), flush=True)


if __name__ == '__main__':
    main()
