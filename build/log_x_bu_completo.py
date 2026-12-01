# Recuperado da conversa de 03/11/2026 (scratchpad log_x_bu_completo.py), só ROOT ajustado para E:oto.
"""Para as secoes em que a contagem do log (so logd.dat externo) ficou abaixo do BU: reabre o arquivo,
le TODOS os logd.dat (externo + aninhados) e conta os votos computados no dia do 2o turno (25/10/2026)."""
import io
import re
import sys
import warnings
import zipfile
from pathlib import Path

warnings.filterwarnings('ignore')
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / 'research/segundo_turno_2026/logs'
DIA = '25/10/2026'
VOTO = 'O voto do eleitor foi computado'
CONT = 'Urna de contingência'

k = ['uf', 'municipality', 'zone', 'section']
s = pd.read_parquet(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'research/anomalias_2t/secoes_2026.parquet', columns=k + ['votos_log'])  # argumento: votos_log do leitor antigo (13/11)
b = pd.read_parquet(ROOT / 'research/padroes_2t/base_2026.parquet', columns=k + ['t2_comp'])
m = s.merge(b, on=k, how='left')
dif = m[m.votos_log.isna() | ((m.votos_log - m.t2_comp) != 0)].copy()
print('secoes a reconferir:', len(dif), '| sem contagem antes (log nao lido):', int(dif.votos_log.isna().sum()),
      '| contagem abaixo do BU:', int((dif.votos_log < dif.t2_comp).sum()))


def membros(data, nome=''):
    """Devolve [(nome, bytes)] de todos os logd.dat, descendo em zips aninhados."""
    if zipfile.is_zipfile(io.BytesIO(data)):
        out = []
        z = zipfile.ZipFile(io.BytesIO(data))
        for i in z.infolist():
            out += membros(z.read(i.filename), nome + '/' + i.filename)
        return out
    return [(nome, data)]


def conta(path):
    logs = membros(path.read_bytes())
    total, urnas, cont, ult = 0, [], False, ''
    for nome, data in logs:
        t = data.decode('latin-1', 'replace')
        v = [l for l in t.splitlines() if l.startswith(DIA) and VOTO in l]
        total += len(v)
        urnas.append((nome.split('/')[-2] if nome.count('/') > 1 else 'ext', len(v)))
        cont |= CONT in t
        if v:
            ult = max(ult, v[-1][11:19])
    return total, len(logs), cont, urnas, ult


rows = []
for r in dif.itertuples(index=False):
    p = LOGS / r.uf / f'o03221{r.uf.lower()}{int(r.municipality):05d}{int(r.zone):04d}{int(r.section):04d}-log.jez'
    if not p.exists():
        rows.append(dict(uf=r.uf, municipality=r.municipality, zone=r.zone, section=r.section, erro='sem arquivo'))
        continue
    try:
        total, nlogs, cont, urnas, ult = conta(p)
    except Exception as exc:
        rows.append(dict(uf=r.uf, municipality=r.municipality, zone=r.zone, section=r.section, erro=repr(exc)[:80]))
        continue
    rows.append(dict(uf=r.uf, municipality=r.municipality, zone=r.zone, section=r.section, bu=int(r.t2_comp),
                     log_antes=(int(r.votos_log) if pd.notna(r.votos_log) else -1), log_completo=total, n_logs=nlogs, contingencia=cont, ultimo_voto=ult))

o = pd.DataFrame(rows)
if 'erro' not in o:  # 13/11: em 03/11 havia 1 erro (SP sem arquivo) e a coluna existia; C2/C4 leem a coluna
    o['erro'] = pd.NA
o.to_csv(ROOT / 'build/log_x_bu_reconferido.csv', sep=';', index=False)
ok = o[o.erro.isna()] if 'erro' in o else o
print('erros:', int(o.erro.notna().sum()) if 'erro' in o else 0)
print('com mais de um log no arquivo:', int((ok.n_logs > 1).sum()), '| com evento de contingencia:', int(ok.contingencia.sum()))
for nome, g in (('sem contagem antes', ok[ok.log_antes < 0]), ('abaixo do BU antes', ok[ok.log_antes >= 0])):
    print(f'{nome}: {len(g)} secoes | log completo == BU em {int((g.log_completo == g.bu).sum())} | >1 log: {int((g.n_logs > 1).sum())} | contingencia: {int(g.contingencia.sum())}')
print('log completo == BU:', int((ok.log_completo == ok.bu).sum()), 'de', len(ok))
r = ok[ok.log_completo != ok.bu]
print('ainda diferentes:', len(r))
print(r.assign(dif=r.log_completo - r.bu).sort_values('dif').to_string(index=False, max_rows=40))
