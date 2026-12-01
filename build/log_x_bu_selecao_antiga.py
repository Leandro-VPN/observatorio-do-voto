"""Refaz a coluna votos_log de research/anomalias_2t/secoes_2026.parquet como era em 03/11/2026 (leitor antigo: só o logd.dat
de primeiro nível do -log.jez), para que build/log_x_bu_completo.py selecione as mesmas seções da rodada de 03/11.

Para as seções com um único logd.dat no pacote, os dois leitores dão a mesma contagem; por isso só são relidos com o leitor antigo
(read_log merge=False, a mesma contagem de scripts/ultimo_voto_2026t2.py) os pacotes com membro aninhado (depth > 0 no cache da
passada de logs 2026-t2). Saída: build/secoes_2026_votos_log_leitor_antigo.parquet (chave + votos_log)."""
import glob
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from auditabr.logs import read_log  # noqa: E402

K = ['uf', 'municipality', 'zone', 'section']
DIA = b'25/10/2026 '
MSG = b'\tVOTA\tO voto do eleitor foi computado\t'
LOGS = ROOT / 'research/segundo_turno_2026/logs'


def conta_antiga(path):
    try:
        raw = read_log(path, merge=False)
    except Exception:  # noqa: BLE001
        return None
    n, i = 0, raw.find(MSG)
    while i >= 0:
        ini = raw.rfind(b'\n', 0, i) + 1
        n += raw.startswith(DIA, ini)
        i = raw.find(MSG, i + len(MSG))
    return n or None                                  # ultimo_voto: sem votos no dia -> sem contagem


s = pd.read_parquet(ROOT / 'research/anomalias_2t/secoes_2026.parquet', columns=K + ['votos_log'])
partes = sorted(glob.glob(str(ROOT / 'research/varredura_forense/logs/2026-t2/part-*.parquet')))
c = pd.concat([pd.read_parquet(p, columns=K + ['depth']) for p in partes], ignore_index=True)
aninh = c[c.depth > 0][K].drop_duplicates()
# as sem contagem hoje ficam sem contagem, com ou sem aninhado (a falta não vem do leitor: a chave não tem log no ultimo_voto)
alvo = aninh.merge(s[s.votos_log.notna()][K], on=K)
print('blocos do cache:', len(partes), '| seções com aninhado:', len(aninh), '| sem contagem hoje:', int(s.votos_log.isna().sum()),
      '| a reler:', len(alvo), flush=True)
novo = []
for r in alvo.itertuples(index=False):
    p = LOGS / r.uf / f'o03221{r.uf.lower()}{int(r.municipality):05d}{int(r.zone):04d}{int(r.section):04d}-log.jez'
    novo.append((*r, conta_antiga(p) if p.exists() else None))
novo = pd.DataFrame(novo, columns=K + ['votos_log_antigo'])
m = s.merge(novo, on=K, how='left', indicator=True)
mud = m._merge == 'both'                          # relidas: vale a contagem antiga (inclusive None)
m.loc[mud, 'votos_log'] = m.loc[mud, 'votos_log_antigo']
print('seções com contagem alterada:', int((m.votos_log.fillna(-1) != s.votos_log.fillna(-1)).sum()),
      '| sem contagem (antigo):', int(m.votos_log.isna().sum()))
m[K + ['votos_log']].to_parquet(ROOT / 'build/secoes_2026_votos_log_leitor_antigo.parquet', index=False)
