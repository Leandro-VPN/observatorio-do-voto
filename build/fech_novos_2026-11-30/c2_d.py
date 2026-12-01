"""Compara com as três seções do C2-01-D: linhas em torno do reinício após 'Voto confirmado' sem 'computado'."""
import re
from pathlib import Path
from auditabr.logs import read_log_members
MASK = re.compile(r"\d{10,13}")
skip = re.compile(r"Verificação de assinatura - Etapa|Espaço |Quantidade de memória|Tamanho da|Serial da MV|Lendo o serial|Mídia de votação gerada|MR gerada|Data e hora da geração|Número de série da MR")
for uf, stem in [("PB", "o03221pb2175000020254"), ("BA", "o03221ba3471100210178"), ("PI", "o03221pi1153300030216"), ("RS", "o03221rs8906000170191")]:
    p = Path(rf"E:\voto\research\segundo_turno_2026\logs\{uf}\{stem}-log.jez")
    for depth, raw in read_log_members(p.read_bytes()):
        lines = [l.rstrip("\r") for l in raw.decode("latin-1").split("\n") if l.startswith("25/10/2026")]
        msgs = [l.split("\t") for l in lines]
        sync = [m[0][11:] + " " + m[4][:70] for m in msgs if len(m) > 4 and ("sincroniza" in m[4] or "uenux.vsu" in m[4] or "bateria" in m[4].lower() and "Urna ligada conectada" not in m[4] or "desligad" in m[4].lower())]
        print("=" * 70, uf, stem, "depth", depth, "linhas do dia", len(lines))
        print("  linhas de sincronização/assinatura/bateria/desligamento:", sync)
        for i, m in enumerate(msgs):
            if len(m) > 4 and m[4].startswith("Voto confirmado") and (i + 1 == len(msgs) or not msgs[i + 1][4].startswith("O voto do eleitor foi computado")):
                print("  --- confirmado sem computado em", m[0][11:])
                for mm in msgs[max(0, i - 3):i + 1]:
                    print("     ", mm[0][11:], mm[1], mm[3], MASK.sub("<N>", mm[4])[:90])
                k = 0
                for mm in msgs[i + 1:]:
                    if skip.search(mm[4]):
                        continue
                    print("     ", mm[0][11:], mm[1], mm[3], MASK.sub("<N>", mm[4])[:90])
                    k += 1
                    if k > 45:
                        break
