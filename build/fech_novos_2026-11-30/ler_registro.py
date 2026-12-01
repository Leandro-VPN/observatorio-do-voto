import pandas as pd, sys
df = pd.read_csv(r"E:\voto\relatorios\verificacoes\varredura_forense\registro_de_achados.csv", sep=";", decimal=",", encoding="utf-8-sig", dtype=str)
print(list(df.columns))
ids = sys.argv[1:]
for i in ids:
    r = df[df["id_sugerido"] == i]
    for _, row in r.iterrows():
        print("=" * 100)
        for c in df.columns:
            print(f"{c}: {row[c]}")
