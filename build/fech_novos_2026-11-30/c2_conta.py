"""Contagem linha a linha, independente do parquet: habilitações por tipo, confirmados, computados, lacunas."""
import sys
from collections import Counter
from datetime import datetime
tot = Counter()
for f in sys.argv[1:]:
    L = []
    for l in open(f, encoding="utf-8"):
        p = l.rstrip("\n").split("\t")
        if len(p) >= 6 and p[1].startswith("25/10/2026"):
            L.append((int(p[0]), datetime.strptime(p[1], "%d/%m/%Y %H:%M:%S"), p[4], p[5]))
    print("=" * 60, f[-15:], "linhas do dia", len(L))
    tipo = None; hab = None; res = Counter(); seq = []
    for i, (n, t, app, m) in enumerate(L):
        if m.startswith("Aguardando digitação do identificador"):
            tipo = None; hab = None
        elif m.startswith("Tipo de habilitação do eleitor"):
            tipo = m.split("[")[1].rstrip("]")
        elif m.startswith("Solicitação de dado pessoal do eleitor para habilitação manual"):
            tipo = "manual"
        elif m.startswith("Ano de nascimento digitado é igual"):
            tipo = tipo or "sem biometria (ano de nascimento)"
        elif m == "Eleitor foi habilitado":
            hab = tipo or "?"
            res["hab:" + hab] += 1
        elif m.startswith("Voto confirmado para"):
            res["conf:" + (hab or "?")] += 1
            nxt = L[i + 1][3] if i + 1 < len(L) else "<fim do log>"
            if not nxt.startswith("O voto do eleitor foi computado"):
                print("  confirmado SEM computado na linha seguinte:", n, t.time(), "tipo", hab, "| seguinte:", nxt[:60])
        elif m.startswith("O voto do eleitor foi computado"):
            res["comp:" + (hab or "?")] += 1
            hab = None
        elif "já votou" in m or "Justificativa" in m:
            print("  ", n, t.time(), m[:60])
    for k in sorted(res):
        print(f"  {k}: {res[k]}"); tot[k] += res[k]
    # lacunas > 10 min entre linhas consecutivas
    for a, b in zip(L, L[1:]):
        d = (b[1] - a[1]).total_seconds()
        if d > 600:
            print(f"  lacuna {d/60:.1f} min: {a[0]} {a[1].time()} [{a[3][:45]}] -> {b[0]} {b[1].time()} [{b[3][:45]}]")
    # linhas periódicas de energia
    print("  energia:", [(t.strftime('%H:%M:%S'), m[m.find('['):][:40]) for n, t, app, m in L if m.startswith("Urna ligada conectada")][:20])
print("TOTAL", dict(sorted(tot.items())))
