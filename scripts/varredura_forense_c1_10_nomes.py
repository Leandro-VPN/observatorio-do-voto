"""C1-10: nomes dos membros "fora do padrão" nos 28 zips oficiais do 2º turno de 2026 (o inventário no HD só tem a contagem).
Lê SÓ o diretório central de cada zip, por HTTP Range, no endereço oficial do TSE. Erro do servidor: espera e tenta de novo;
recusa (401/403/429): para, sem contornar. Saída: relatorios/verificacoes/varredura_forense/C1/C1-10_2026t2_outros_nomes.csv"""
import sys
import time
import zipfile
from pathlib import Path

import httpx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import integridade_check as C  # noqa: E402

from auditabr.acquisition import RemoteZipReader  # noqa: E402

URL = 'https://cdn.tse.jus.br/estatistica/sead/eleicoes/eleicoes2026/arqurnatot/bu_imgbu_logjez_rdv_vscmr_2026_2t_{}.zip'
UFS = 'AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO ZZ'.split()
OUT = ROOT / 'relatorios' / 'verificacoes' / 'varredura_forense' / 'C1' / 'C1-10_2026t2_outros_nomes.csv'


def diretorio(uf):
    for tent in range(6):
        try:
            with RemoteZipReader(URL.format(uf), budget=512 * 1024 ** 2) as rz, zipfile.ZipFile(rz) as z:
                return [(i.filename, i.file_size, i.compress_size, '%04d-%02d-%02d %02d:%02d:%02d' % i.date_time) for i in z.infolist()]
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in (401, 403, 429):
                raise SystemExit(f'{uf}: servidor recusou ({exc.response.status_code}): interrompido, sem contornar') from None
            if exc.response.status_code < 500 or tent == 5:
                raise
        except httpx.TransportError:
            if tent == 5:
                raise
        time.sleep(30 * 2 ** tent)


def main():
    linhas, resumo = [], []
    for uf in UFS:
        mem = diretorio(uf)
        tipos = {}
        for nome, tam, ctam, data in mem:
            m = C.MEMBER.match(Path(nome).name)
            t = C.TYPE[m.group('a') or m.group('b')] if m else 'outro'
            tipos[t] = tipos.get(t, 0) + 1
            if not m:
                linhas.append({'uf': uf, 'membro': nome, 'bytes': tam, 'bytes_comprimidos': ctam, 'data_no_zip': data})
        resumo.append({'uf': uf, 'membros': len(mem), **tipos})
        print(uf, len(mem), tipos, flush=True)
        time.sleep(1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(linhas).to_csv(OUT, sep=';', decimal=',', encoding='utf-8-sig', index=False)
    pd.DataFrame(resumo).fillna(0).to_csv(OUT.with_name('C1-10_2026t2_membros_por_tipo.csv'), sep=';', decimal=',', encoding='utf-8-sig', index=False)
    print('outros:', len(linhas), '->', OUT, flush=True)


if __name__ == '__main__':
    main()
