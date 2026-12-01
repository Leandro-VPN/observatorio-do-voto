"""C1-10: lê o conteúdo (47 bytes cada) dos 77 membros *.id dos zips oficiais de 2026-t2, por HTTP Range. Sem contornar recusa."""
import json
import sys
import time
import zipfile
from pathlib import Path

import httpx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from auditabr.acquisition import RemoteZipReader  # noqa: E402

URL = 'https://cdn.tse.jus.br/estatistica/sead/eleicoes/eleicoes2026/arqurnatot/bu_imgbu_logjez_rdv_vscmr_2026_2t_{}.zip'
C1 = ROOT / 'relatorios' / 'verificacoes' / 'varredura_forense' / 'C1'
d = pd.read_csv(C1 / 'C1-10_2026t2_outros_nomes.csv', sep=';', decimal=',', encoding='utf-8-sig')
d = d[d.membro.str.endswith('.id')]
out = []
for uf, g in d.groupby('uf'):
    try:
        with RemoteZipReader(URL.format(uf), budget=512 * 1024 ** 2) as rz, zipfile.ZipFile(rz) as z:
            for nome in g.membro:
                b = z.read(nome)
                out.append({'uf': uf, 'membro': nome, 'bytes': len(b), 'conteudo_hex': b.hex(), 'conteudo_texto': b.decode('latin-1')})
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (401, 403, 429):
            raise SystemExit(f'{uf}: servidor recusou ({exc.response.status_code}): interrompido, sem contornar') from None
        raise
    print(uf, len(g), flush=True)
    time.sleep(1)
pd.DataFrame(out).to_csv(C1 / 'C1-10_2026t2_ids_conteudo.csv', sep=';', encoding='utf-8-sig', index=False)
print(json.dumps(out[:3], ensure_ascii=False))
