"""Checagem C1-08 do mapa: verificação offline (sem rede) de manifesto assinado × log × BU nas UFs que NÃO entraram na
conferência de integridade por zip (que cobriu 11 UFs de 2022-t1 a 2026-t1), para 2022-t1, 2022-t2, 2024-t1, 2024-t2 e
2026-t1. O 2º turno de 2026 está em scripts/integridade_t2_local.py.

  manifesto: research/assinaturas/<pleito>/<UF>/<stem>.vscmr (2022) ou <stem>-vota.vsc (2024/2026)
  log:       research/{estados|municipais}/<UF>/<pleito>/logs/<stem>.logjez (2022) ou <stem>-log.jez
  BU:        research/bu_urna/<pleito>/<UF>/part-*.parquet (bu_raw)

Mesma função da conferência original (integridade_lib.check_urn). Saída separada, retomável por pleito/UF:
research/integridade/resultado_local_demais_ufs/<pleito>_<UF>.parquet
  integridade_local.py <pleito> [UF ...] [--threads 6]"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
import integridade_lib as I  # noqa: E402

BASE = ROOT / 'research'
OUT = BASE / 'integridade' / 'resultado_local_demais_ufs'
PLEITOS = ['2022-t1', '2022-t2', '2024-t1', '2024-t2', '2026-t1']


def pasta_logs(pleito, uf):
    return BASE / ('municipais' if pleito.startswith('2024') else 'estados') / uf / pleito / 'logs'


def uf_(pleito, uf, threads):
    dest = OUT / f'{pleito}_{uf}.parquet'
    if dest.exists():
        print(pleito, uf, 'JA CONCLUIDO', flush=True)
        return
    mandir, logdir = BASE / 'assinaturas' / pleito / uf, pasta_logs(pleito, uf)
    suf_man, suf_log = ('.vscmr', '.logjez') if pleito.startswith('2022') else ('-vota.vsc', '-log.jez')
    mans = sorted(p.name[:-len(suf_man)] for p in mandir.iterdir() if p.name.endswith(suf_man))
    if not mans:
        print(pleito, uf, 'sem arquivo de assinatura no HD (UF da conferência por zip): pulada', flush=True)
        return
    partes = sorted((BASE / 'bu_urna' / pleito / uf).glob('part-*.parquet'))
    bu = pd.concat([pd.read_parquet(p, columns=['stem', 'bu_raw']) for p in partes], ignore_index=True) if partes else pd.DataFrame(
        {'stem': [], 'bu_raw': []})
    assert bu.stem.is_unique, f'{pleito} {uf}: stem repetido em bu_urna'
    bus = dict(zip(bu.stem, bu.bu_raw))
    tem_logs = logdir.exists()
    stems = sorted(set(mans) | set(bus))
    com_man = set(mans)

    def job(stem):
        row = {'urna': stem, 'log_nome': stem + suf_log, 'log_local': False, 'bu_local': stem in bus}
        try:
            if stem not in com_man:
                row['erro'] = 'sem arquivo de assinatura no HD'
                return row
            files = {}
            lp = logdir / row['log_nome']
            if tem_logs and lp.exists():
                files['log'] = lp.read_bytes()
                row['log_local'] = True
            if bus.get(stem) is not None:
                files['bu'] = bytes(bus[stem])
            row.update(I.check_urn((mandir / (stem + suf_man)).read_bytes(), files))
        except Exception as exc:  # noqa: BLE001
            row['erro'] = repr(exc)[:200]
        return row

    t0 = time.monotonic()
    with ThreadPoolExecutor(threads) as ex:
        rows = list(ex.map(job, stems))
    df = pd.DataFrame(rows)
    df.insert(0, 'uf', uf)
    df.insert(0, 'pleito', pleito)
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix('.tmp')
    df.to_parquet(tmp, index=False)
    tmp.replace(dest)

    def n(c):
        return int(df[c].eq(True).sum()) if c in df else 0
    print(pleito, uf, 'CONCLUIDO urnas', len(df), '| manifesto', n('manifest_ok'), '| cadeia', n('cadeia_ok'), '| log no HD', n('log_local'),
          '| log hash', n('log_hash_ok'), '| log assin', n('log_assinatura_ok'), '| bu hash', n('bu_hash_ok'), '| bu assin', n('bu_assinatura_ok'),
          '| erro', int(df.erro.notna().sum()) if 'erro' in df else 0, f'| {(time.monotonic() - t0) / 60:.1f} min', flush=True)


def main():
    threads = int(sys.argv[sys.argv.index('--threads') + 1]) if '--threads' in sys.argv else 6
    assert len(I.ac_certs()) == 3, 'faltam os certificados das ACs em research/integridade/ac'
    args = [a for a in sys.argv[1:] if not a.startswith('--') and not a.isdigit()]
    pleitos = [a for a in args if a in PLEITOS] or PLEITOS
    pedidas = [a for a in args if a.isalpha() and len(a) == 2]
    for pleito in pleitos:
        for uf in pedidas or sorted(p.name for p in (BASE / 'assinaturas' / pleito).iterdir() if p.is_dir()):
            uf_(pleito, uf, threads)


if __name__ == '__main__':
    main()
