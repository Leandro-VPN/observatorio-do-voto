"""Recria os catálogos CKAN do portal de dados abertos do TSE que os coletores usam para achar os zips.

Os coletores (bu_capture_all.py, ceft_capture.py, profile_capture.py) leem o catálogo de cada ano de uma pasta fixa:
research/catalogo-2014-2018 (2014, 2018), research/catalogo-municipais (2012, 2016, 2020, 2024) e
research/bahia-presidente-2022-2026 (2022, 2026). Se essas pastas se perderem (disco de dados novo), este script baixa
de novo só os metadados (sem dados) e grava <pasta>/catalog/<ano>.json e o manifesto com hash.
Como repetir: python scripts/recria_catalogos.py [anos separados por vírgula]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from auditabr.catalog import Catalog  # noqa: E402

PASTAS = {2012: 'research/catalogo-municipais', 2014: 'research/catalogo-2014-2018', 2016: 'research/catalogo-municipais',
          2018: 'research/catalogo-2014-2018', 2020: 'research/catalogo-municipais', 2022: 'research/bahia-presidente-2022-2026',
          2024: 'research/catalogo-municipais', 2026: 'research/bahia-presidente-2022-2026'}


def main(anos=None):
    falhas = []
    for ano in anos or sorted(PASTAS):
        cat = Catalog(ROOT / PASTAS[ano])
        try:
            r = cat.discover(ano)
            print(ano, PASTAS[ano], 'datasets', len(r['datasets']), 'recursos', len(cat.resources(ano)), r.get('status'), flush=True)
        except Exception as exc:
            falhas.append(ano)
            print(ano, 'FALHOU', repr(exc)[:200], flush=True)
    return 1 if falhas else 0


if __name__ == '__main__':
    sys.exit(main([int(x) for x in sys.argv[1].split(',')] if len(sys.argv) > 1 else None))
