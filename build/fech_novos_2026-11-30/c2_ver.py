import sys, re
f, t0, t1 = sys.argv[1], sys.argv[2], sys.argv[3]
skip = re.compile(r"Verificação de assinatura|Espaço |Quantidade de memória|Tamanho da|Serial da MV|Lendo o serial|Mídia de votação gerada|MR gerada|Data e hora da geração|Número de série da MR|Solicita digital\. |Capturada a digital|Número de tentativas")
for l in open(f, encoding="utf-8"):
    p = l.rstrip("\n").split("\t")
    if len(p) < 6 or not p[1].startswith("25/10/2026"):
        continue
    h = p[1][11:]
    if not (t0 <= h <= t1):
        continue
    if skip.search(p[5]) and "-v" not in sys.argv:
        continue
    print(p[0], h, p[2][:4], p[4], p[5][:170])
