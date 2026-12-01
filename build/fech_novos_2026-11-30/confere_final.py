import json, os, re
import pandas as pd
T = os.path.join(os.environ["TEMP"], "fech_novos")
r = pd.read_csv(os.path.join(T, "c611_resumo.csv"), sep=";", decimal=",", encoding="utf-8-sig")
print("rep_votavel por UF/pleito:", r.rep_votavel.tolist(), "soma", int(r.rep_votavel.sum()))
for i in ("C2-01-F", "C6-07-A", "C6-09-A", "C6-11-A"):
    p = rf"E:\voto\research\varredura_forense\fechamentos\{i}.json"
    j = json.load(open(p, encoding="utf-8"))
    falta = [k for k in ("id_sugerido", "status_final", "status_anterior", "resumo", "reproducao", "artefatos_testados", "hipoteses", "controles", "materialidade", "o_que_falta", "nao_conferido", "altera_publicado", "errata") if k not in j]
    txt = open(p, encoding="utf-8").read()
    print(i, j["status_final"], "bateu", j["reproducao"]["bateu"], "altera", j["altera_publicado"], "faltando", falta, "| sequências de 12 dígitos:", len(re.findall(r"(?<!\d)\d{12}(?!\d)", txt)),
          "| palavras vetadas:", [w for w in ("fraude", "manipula", "suspeit") if w in txt.lower()], "| frases no resumo:", len(re.findall(r"[.!?](\s|$)", j["resumo"])))
for f in ("membro0_d1.txt", "membro1_d0.txt"):
    q = os.path.join(T, f)
    if os.path.exists(q):
        t = open(q, encoding="utf-8").read()
        print(f, "linhas com 'encerramento:'", [l.split("\t")[-1][:60] for l in t.split("\n") if "digitado para encerramento" in l], "| sequências de 10+ dígitos na mensagem:", len(re.findall(r"\t[^\t]*\d{10,}[^\t]*$", t, flags=re.M)))
