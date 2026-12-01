"""Liga (hardlink) os -vota.vsc do 2º turno de 2026 de research/assinaturas/2026-t2/<UF> em
research/segundo_turno_2026/manifestos/<UF>, onde scripts/integridade_check.py t2 os reaproveita.
Substitui o laço de `ln` do sh (um processo por arquivo, ~900/min no HD). Imprime o total ligado."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UFS = sys.argv[1:] or 'BA CE MG PA PB PE PI PR RJ RN RS SC SE SP'.split()
tot = novos = 0
for uf in UFS:
    src, dst = ROOT / 'research/assinaturas/2026-t2' / uf, ROOT / 'research/segundo_turno_2026/manifestos' / uf
    dst.mkdir(parents=True, exist_ok=True)
    ja = {e.name for e in os.scandir(dst)}
    n = 0
    for e in os.scandir(src):
        if not e.name.endswith('-vota.vsc'):
            continue
        tot += 1
        if e.name not in ja:
            os.link(e.path, dst / e.name)
            n += 1
    novos += n
    print(uf, 'novos', n, flush=True)
print('total vsc', tot, '| ligados agora', novos)
