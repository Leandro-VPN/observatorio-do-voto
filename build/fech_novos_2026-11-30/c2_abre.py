"""Abre o pacote RS 89060/17/191 de 2026-t2 e despeja os logs com títulos mascarados (só para leitura local)."""
import hashlib, re, sys
from collections import Counter
from pathlib import Path
from auditabr.logs import read_log_members

P = Path(r"E:\voto\research\segundo_turno_2026\logs\RS\o03221rs8906000170191-log.jez")
OUT = Path(sys.argv[1])
data = P.read_bytes()
print("pacote bytes", len(data), "sha512", hashlib.sha512(data).hexdigest()[:16])
mem = read_log_members(data)
print("membros:", [(d, len(r)) for d, r in mem])
MASK = re.compile(r"\d{10,13}")
for k, (depth, raw) in enumerate(mem):
    txt = raw.decode("latin-1")
    lines = txt.split("\n")
    lines = [l.rstrip("\r") for l in lines if l.strip()]
    print("=" * 80)
    print("membro", k, "depth", depth, "linhas", len(lines), "primeira", MASK.sub("<N>", lines[0])[:120])
    print("ultima", MASK.sub("<N>", lines[-1])[:160])
    seriais = Counter(l.split("\t")[2] for l in lines if l.count("\t") >= 4)
    print("seriais", seriais.most_common(5))
    dias = Counter(l[:10] for l in lines)
    print("dias", sorted(dias.items(), key=lambda x: (x[0][6:10], x[0][3:5], x[0][:2])))
    ncampos = Counter(l.count("\t") for l in lines)
    print("tabs por linha", ncampos)
    dia = [l for l in lines if l.startswith("25/10/2026")]
    msgs = Counter()
    for l in dia:
        f = l.split("\t")
        m = f[4] if len(f) > 4 else l
        m = re.sub(r"\d+", "#", m)
        msgs[(f[3] if len(f) > 3 else "?", m)] += 1
    print("--- mensagens do dia 25/10 (normalizadas) ---")
    for (app, m), n in sorted(msgs.items(), key=lambda x: -x[1]):
        print(f"{n:5d}  {app:8s} {m[:150]}")
    with open(OUT / f"membro{k}_d{depth}.txt", "w", encoding="utf-8") as fh:
        for i, l in enumerate(lines):
            f = l.split("\t")
            # tira o hash final e mascara sequências longas de dígitos na mensagem
            if len(f) >= 5:
                f[4] = MASK.sub("<N>", f[4])
                l2 = "\t".join(f[:5])
            else:
                l2 = MASK.sub("<N>", l)
            fh.write(f"{i}\t{l2}\n")
