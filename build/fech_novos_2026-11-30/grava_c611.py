import json, os
from pathlib import Path
TMP = os.path.join(os.environ["TEMP"], "fech_novos")
j = {
 "id_sugerido": "C6-11-A",
 "status_final": "PLAUSIVEL-EXPLICAVEL",
 "status_anterior": "PLAUSIVEL-EXPLICAVEL",
 "resumo": "Refiz a contagem por caminho próprio (resíduo z recalculado para presidente e governador, BWEB de governador lido por consulta DuckDB): 81 seções além de 3 desvios-padrão nos dois cargos (9 em 2014, 44 em 2018, 28 em 2022) em 477.468 seções e 15 combinações de UF e pleito, contra 15,0 esperadas sob independência; bate. A referência por independência é a errada: com a correlação medida entre os dois resíduos e as caudas observadas de cada um, esperam-se de 44 (permutação do resíduo de um cargo sobre o outro) a 52 seções (cópula gaussiana com as caudas marginais observadas); a normal bivariada pura dá 19, mas subestima porque as caudas reais são mais pesadas que as da normal. O excesso passa de 5,4 vezes para 1,5 a 1,8 vez; em 2022 não há excesso (28 contra 21 a 25), e o que resta está em 2018 (44 contra 20 a 23; RJ 22 contra 8, MG 14 contra 5 a 8) e 2014 (9 contra 3 a 4). A razão entre observado e esperado cresce de forma contínua com o limiar (1,06 em 1,5 dp; 1,16 em 2; 1,37 em 2,5; 1,54 em 3), o que indica dependência de cauda da distribuição inteira e não um grupo isolado de seções. O sinal é coerente com voto casado em 79 das 81. O comparecimento dessas seções mudou entre os turnos quase como nas vizinhas (desvio mediano de 1,3 p.p. contra 0,9), o número de aptos mudou em 8 delas (9,9% contra 6,4%) e a agregação em nenhuma: a leitura 'mudou quem compareceu' não aparece nas contagens. O que as distingue é a composição do 1º turno e a posição no prédio: em 2018, 68% delas são a seção de número mais alto do prédio (12% nas demais) e a fatia de votos fora dos dois finalistas no 1º turno difere do prédio em 8,4 p.p. (2,4 nas demais). Nenhuma seção se repete entre pleitos, nenhum prédio tem duas, e as 81 somam 22.586 comparecimentos no 2º turno.",
 "reproducao": {
  "numero_principal": "81 seções extremas (> 3 dp) nos dois cargos, contra 15 esperadas sob independência (2014: 9 × 1,4; 2018: 44 × 9,9; 2022: 28 × 3,7), em 15 combinações de UF e pleito",
  "refeito": "81 (9, 44, 28) contra 14,97 (1,41; 9,85; 3,71); 477.468 seções; por UF e pleito iguais ao CSV publicado (RJ 2018 22, SP 2022 22, MG 2018 14, RS 2014 6, SP 2018 6); correlação entre os resíduos de −0,439 (SP 2022) a +0,151 (BA 2022)",
  "bateu": True,
  "como": "Presidente: research/padroes_2t/base_<ano>.parquet (t1_A, t1_B, t2_A, t2_B, voting_place), z = (A2 − v2·q)/raiz(v2·q·(1−q)), q = fatia da seção no 1º turno + mudança das outras seções do prédio, prédios com 3 ou mais seções; função própria. Governador: research/bu/<ano>-t1 e -t2/<UF>_GOVERNADOR.parquet (CD_MUNICIPIO, NR_ZONA, NR_SECAO, NR_VOTAVEL, QT_VOTOS; linhas distintas; sem 95 e 96; finalistas = os dois mais votados do 2º turno), mesmo z com o prédio da base. Extrema = |z| > 3 desvios-padrão do z na UF e pleito. Não usei residuo_z, governador nem c6_11 do script. Lista das 81 em " + os.path.join(TMP, "C6-11-A_81_secoes.csv") + "."
 },
 "artefatos_testados": [
  {"hipotese": "o 'esperado ao acaso' supõe independência entre resíduos que são correlacionados",
   "teste": "três referências que respeitam a dependência, por UF e pleito e somadas: (1) normal bivariada com a correlação medida e limiares em 3 dp; (2) cópula gaussiana com a correlação de postos medida e as frações de cauda observadas em cada cargo, por quadrante; (3) regressão de z de governador sobre z de presidente e permutação do resíduo (preserva a dependência linear e a cauda do resíduo)",
   "resultado": "esperadas: (1) 19,1 (1,7; 4,2; 13,2 por pleito); (2) 52,5 (3,9; 23,3; 25,2); (3) 44,2 (3,4; 20,2; 20,7). Observadas 81 (9; 44; 28). Probabilidade de Poisson de 81 ou mais: 1,5e-4 contra (2) e 4,7e-7 contra (3). Por pleito contra (2): 2014 p 0,018; 2018 p 8,8e-5; 2022 p 0,32. Por UF: RJ 2018 22 × 7,6; MG 2018 14 × 8,1; RS 2014 6 × 2,5; SP 2022 22 × 19,5; SP 2018 6 × 4,1"},
  {"hipotese": "as 81 são um grupo à parte e não a ponta de uma dependência contínua",
   "teste": "razão observado / cópula por limiar (1,5 a 3,5 dp), todas as UFs e pleitos",
   "resultado": "1,5 dp: 10.390 × 9.799 (1,06); 2 dp: 2.020 × 1.734 (1,16); 2,5 dp: 393 × 287 (1,37); 3 dp: 81 × 52 (1,54); 3,5 dp: 17 × 10,7 (1,60). Em 3 dp por pleito: 2014 2,3; 2018 1,9; 2022 1,1. O afastamento cresce de forma contínua com o limiar"},
  {"hipotese": "linhas repetidas ou divergentes no BWEB de governador",
   "teste": "linhas distintas por seção e votável e contagem de pares (seção, votável) com mais de um valor de QT_VOTOS",
   "resultado": "nenhum par com mais de um valor nas 15 combinações (30 arquivos)"},
  {"hipotese": "agregação ou desmembramento de seção entre os turnos",
   "teste": "aptos do 1º e do 2º turno (base) e DS_AGREGADAS do BWEB de governador nos dois turnos (2018 e 2022; o arquivo de 2014 não tem a coluna)",
   "resultado": "aptos diferentes em 8 das 81 (9,9%; 0 de 9, 3 de 44, 5 de 28) contra 6,4% nas demais; a maior diferença entre as listadas é de 1 eleitor; agregação diferente entre os turnos em nenhuma; alguma agregada em 5 das 81 (6,2%) contra 1,4%"},
  {"hipotese": "troca de urna",
   "teste": "2022: troca no dia e contingência no log (painel próprio de logs_2022-t2 e -t1); 2018 e 2022: NR_URNA_EFETIVADA do BWEB nos dois turnos",
   "resultado": "2022: nenhuma das 28 com troca no dia no 2º nem no 1º turno (1,18% nas demais), 1 com log de contingência no pacote (3,6% × 4,6%), a mesma urna (série) nos dois turnos em todas. Urna efetivada diferente entre os turnos: 3 das 81 (3,7% × 2,5%), todas em 2018 (3 de 44)"}
 ],
 "hipoteses": [
  {"hipotese": "mudança de quem compareceu entre os turnos na seção, que afeta os dois cargos",
   "previsao": "o comparecimento dessas seções varia entre os turnos mais que nas vizinhas do prédio",
   "o_que_os_dados_mostram": "módulo da variação do comparecimento menos a mediana do prédio: mediana 1,26 p.p. nas 81 contra 0,91 nas demais (Mann-Whitney p 0,03); comparecimento do 2º sobre o do 1º turno: 1,9% contra 1,7% de diferença mediana (p 0,39); acima de 5 p.p. do prédio: 2 das 81. Total 22.581 no 1º turno e 22.586 no 2º. A troca de eleitores com total constante não é observável nestes dados",
   "sustenta": False},
  {"hipotese": "composição do eleitorado da seção diferente da do prédio (seção mais nova, votos do 1º turno fora dos dois finalistas) com voto casado no 2º turno",
   "previsao": "sinal dos dois resíduos coerente com o alinhamento entre os finalistas; seções concentradas numa posição do prédio; 1º turno da seção diferente do prédio nos dois cargos",
   "o_que_os_dados_mostram": "sinal coerente em 79 das 81 (9/9, 43/44, 27/28; nas seções com |z| > 2 dp nos dois, 87%; no total das seções, 56,5%). Seção de número mais alto do prédio: 44% em 2014, 68% em 2018, 21% em 2022, contra 15%, 12% e 12% nas demais; posto médio do número 0,69, 0,92 e 0,68 contra 0,56–0,58. Fatia de 'terceiros' (comparecimento menos os dois finalistas de presidente) no 1º turno, diferença para o prédio: 8,4 p.p. em 2018 contra 2,4 nas demais (40,9% × 33,8% do comparecimento). Em 2022 o que difere é a fatia entre os finalistas no 1º turno: 8,6 p.p. do prédio no 1º turno e 3,1 no 2º para presidente (demais 2,6 e 2,4); 10,9 e 4,0 para governador. É compatível e as três previsões se confirmam, mas a idade ou a data de alistamento do eleitorado dessas seções não foi observada, e um ajuste linear pela composição do 1º turno não reduz a contagem (ver controles)",
   "sustenta": True},
  {"hipotese": "ruído independente de cauda pesada em cada cargo (sem causa comum)",
   "previsao": "sinais dos dois resíduos sem relação: cerca de metade coerente",
   "o_que_os_dados_mostram": "79 de 81 coerentes (binomial contra 1/2: p 3e-21)",
   "sustenta": False},
  {"hipotese": "algo próprio da urna ou da seção naquele dia",
   "previsao": "mais troca de urna ou contingência nas extremas; seções repetidas entre pleitos ou concentradas num prédio",
   "o_que_os_dados_mostram": "2022: nenhuma troca no dia nas 28; nenhuma chave repetida entre os três pleitos; nenhum prédio com 2 ou mais no mesmo pleito; os municípios com mais seções são as capitais (Rio de Janeiro 9 em 2018, São Paulo 9 em 2022). Para 2014 e 2018 não há log para conferir o processo",
   "sustenta": False}
 ],
 "controles": "Referências com dependência (acima) e razão por limiar. Contagem das extremas num só cargo: 2.506 só em presidente e 2.573 só em governador; nessas, aptos diferentes entre os turnos em 7,8% e 4,1% (6,4% nas não extremas). Teste que NÃO confirmou: tirando de cada z a parte linear nos desvios do 1º turno (terceiros e fatia entre finalistas, dos dois cargos; R² de 7% a 44% para presidente e de 21% a 68% para governador), a correlação entre os resíduos fica mais forte (SP 2022 −0,68) e a contagem de extremas nos dois sobe para 149, contra 103 a 113 esperadas com dependência (razão 1,3 a 1,45); só 25 das 81 originais continuam extremas nos dois. O ajuste desloca o limiar e não serve de prova da hipótese de composição. Sem teste para 2026 (não há BWEB de governador do 2º turno no disco).",
 "materialidade": "81 seções em três pleitos: 22.586 comparecimentos no 2º turno (2.412 em 2014, 12.234 em 2018, 7.940 em 2022; mediana 301 por seção) e 20.648 votos válidos para presidente. A diferença entre os votos de A observados e os previstos pelo modelo nessas seções soma 1.983 votos em módulo (210, 1.290 e 483) e, com sinal, −23, +1.073 e +18. Margens nacionais do 2º turno (soma de t2_A e t2_B na base): 3.459.963 em 2014, 10.756.941 em 2018, 2.139.645 em 2022. O excesso sobre a referência com dependência é de 29 a 37 seções.",
 "o_que_falta": "Perfil do eleitorado por seção (idade, data de alistamento) de 2014, 2018 e 2022 para confirmar que as seções de número mais alto têm eleitorado diferente; votos por candidato do 1º turno (todos, não só os finalistas) para medir a transferência; BWEB de governador do 2º turno de 2026; caderno de votação para saber se os mesmos eleitores compareceram nos dois turnos.",
 "nao_conferido": "Não conferi os votos de presidente da base contra o BWEB de presidente. Não li logs de 2014 e 2018 (não há na base de logs). A referência por cópula gaussiana e a por permutação do resíduo são modelos de dependência, não a distribuição verdadeira: uma dependência de cauda mais forte que a gaussiana explicaria o resto, e isso não foi separado de um efeito próprio de RJ e MG em 2018. 'Terceiros' inclui brancos e nulos (calculado como comparecimento menos os dois finalistas). Não identifiquei por nome os candidatos finalistas; o alinhamento foi medido pelo sinal da correlação (dos resíduos e das fatias) em cada UF e pleito. A coluna de agregação não existe no BWEB de 2014.",
 "altera_publicado": False,
 "errata": "Sem correção de número. Precisão para o registro: (1) a comparação '81 contra 15' usa independência; com a dependência medida a referência é de 44 a 52, e em 2022 (28 contra 21 a 25) não há excesso; (2) a hipótese 'mudança de quem compareceu' não tem apoio nas contagens de comparecimento; o que distingue as seções é a composição do 1º turno e a posição no prédio (em 2018, 68% são a seção de número mais alto do prédio)."
}
p = Path(r"E:\voto\research\varredura_forense\fechamentos\C6-11-A.json")
p.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
print("gravado", p, p.stat().st_size)
