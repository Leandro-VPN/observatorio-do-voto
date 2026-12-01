import json
from pathlib import Path
j = {
 "id_sugerido": "C6-09-A",
 "status_final": "PLAUSIVEL-EXPLICAVEL",
 "status_anterior": "PLAUSIVEL-EXPLICAVEL",
 "resumo": "Refiz as matrizes de correlação de postos por caminho próprio: distância de Frobenius entre 2022-t2 e 2026-t2 de 0,1525 dentro do prédio e 0,4253 bruta; fatia de A × variação do comparecimento 0,021 → 0,082; variação do voto × habilitação manual +0,035 → −0,019; fatia de A × habilitação manual 0,020 → 0,058. Tudo bate. A referência 'metades do mesmo pleito' (0,023) mede só ruído de amostragem e não serve de régua para 'pleitos diferentes': com as cinco variáveis que existem na base desde 2018 (fatia, variação do voto, variação do comparecimento, habilitação manual do BU, encerramento), a distância dentro do prédio é 0,264 entre 2018 e 2022 e 0,133 entre 2022 e 2026; entre os 1ºs turnos de 2022 e 2026 é 0,274; entre o 1º e o 2º turno do mesmo ano é 1,17 (2022) e 1,14 (2026). A distância 2022×2026 dos 2ºs turnos é a menor de todas as comparações entre votações distintas. A troca de sinal de 'variação do voto × manual' segue a previsão da leitura por composição nos três pleitos com dado (o sinal é o oposto do gradiente da variação do voto pelo número da seção: 2018 −0,059, 2022 +0,035, 2026 −0,019), mas o controle pelo posto da seção no prédio só tira cerca de metade da diferença (+0,023 × −0,009; com mais controles +0,021 × −0,007) e o modelo da urna não muda nada. A maior mudança, fatia de A × variação do comparecimento, não é tocada por nenhum controle (0,019 → 0,080), aparece em 25 de 27 UFs e é a mais alta dos quatro pleitos (2014 0,001; 2018 0,021; 2022 0,021; 2026 0,083): é um padrão geral de comparecimento, sem variável de processo associada, e fica sem explicação testada. Nenhuma correlação dentro do prédio entre voto e troca de urna, voto tardio, encerramento ou cancelamento passa de 0,02 em nível nacional no 2º turno (máximo 0,011).",
 "reproducao": {
  "numero_principal": "Frobenius 2022-t2 × 2026-t2: 0,153 dentro do prédio (0,425 bruta), contra 0,025 entre metades; fatia de A × variação do comparecimento 0,02 → 0,08; variação do voto × habilitação manual 0,04 → −0,02",
  "refeito": "0,1525 e 0,4253; metades 0,0235 (2022) e 0,0232 (2026), máximos 0,031 e 0,028 (sorteios meus); fatia_a × dcomp +0,0214 → +0,0824; swing × manual +0,0350 → −0,0186; fatia_a × manual +0,0198 → +0,0583; 470.892 e 497.879 seções",
  "bateu": True,
  "como": "Painel próprio em DuckDB: research/padroes_2t/base_<ano>.parquet (t1_A, t1_B, t2_A, t2_B, t1_comp, t1_aptos, t2_comp, t2_aptos, t2_enc_bsb, voting_place) + research/varredura_forense/logs/logs_<ano>-t2.parquet, linha com depth = 0 e papel = 'secao' (cat_manual, votos_apos_17h, cancelamentos sobre votos_dia; contingencia e contingencia_instante para a troca no dia). Oito variáveis centradas na média do prédio, postos, correlação de Pearson dos postos; norma de Frobenius da diferença das matrizes. Sem uso de _matriz nem de painel() do script."
 },
 "artefatos_testados": [
  {"hipotese": "a distância 0,153 é grande porque a referência (metades do mesmo pleito) é pequena demais",
   "teste": "mesma distância entre outros pares de votações: pleitos anteriores (variáveis da base), 1ºs turnos, 1º × 2º turno do mesmo ano",
   "resultado": "dentro do prédio, 5 variáveis da base: 2018×2022 0,264; 2022×2026 0,133. 3 variáveis: 2014×2018 0,064; 2018×2022 0,218; 2022×2026 0,093. 8 variáveis: 1º turno de 2022 × 1º turno de 2026 0,274; 1º × 2º turno de 2022 1,172; de 2026 1,142 (puxadas por voto tardio × encerramento, 0,78/0,76 no 1º turno e 0,17/0,15 no 2º, e por fatia × variação do voto, que troca de sinal por construção). Bruta: 2018×2022 0,512; 2022×2026 0,377"},
  {"hipotese": "a mudança de 'variação do voto × manual' vem da medida de habilitação manual tirada do log",
   "teste": "mesma correlação com a habilitação manual do BU (t2_manual / t2_comp da base)",
   "resultado": "+0,035 em 2022 e −0,019 em 2026, iguais às do log; em 2018, −0,059"},
  {"hipotese": "a mudança é de poucas UFs",
   "teste": "correlações dentro do prédio por UF nos dois pleitos",
   "resultado": "fatia × variação do comparecimento sobe em 25 de 27 UFs (mediana 0,044 → 0,076); variação do voto × manual cai em 26 de 27 (mediana +0,035 → −0,018; positiva em 27 UFs em 2022 e em 4 em 2026); fatia × manual sobe em 24 de 27"}
 ],
 "hipoteses": [
  {"hipotese": "o sentido da variação do voto por posição da seção no prédio (proxy de idade) muda de pleito para pleito, e a habilitação manual cai com o número da seção; daí o sinal de 'variação do voto × manual'",
   "previsao": "o sinal da correlação é o oposto do sinal do gradiente da variação do voto pelo número da seção em cada pleito; com o posto da seção como controle a diferença entre pleitos some",
   "o_que_os_dados_mostram": "gradiente da variação do voto pelo posto (C6-06, refeito para 2022 e 2026): +1,86 em 2018, −0,40 em 2022, +0,35 em 2026; correlação variação × manual: −0,059, +0,035, −0,019 — sinal previsto nos três. Manual × posto: −0,20 e −0,19 (postos). Com o posto como controle: +0,023 (2022) e −0,009 (2026); com posto no prédio, posto na zona, log de aptos e modelo: +0,021 e −0,007. A diferença cai de 0,054 para 0,028–0,032: cerca de metade, não toda",
   "sustenta": True},
  {"hipotese": "a mudança do parque de urnas entre 2022 e 2026 altera a habilitação manual e explica a mudança",
   "previsao": "com o modelo da urna como controle as correlações com 'manual' se aproximam entre os pleitos",
   "o_que_os_dados_mostram": "controle por modelo (UE2009 a UE2020 em 2022; UE2013 a UE2022 em 2026): variação × manual +0,036 e −0,019; fatia × manual +0,021 e +0,058 — sem alteração",
   "sustenta": False},
  {"hipotese": "a relação entre a fatia de A e a variação do comparecimento mudou em 2026 por comportamento do eleitorado (quem voltou ou deixou de voltar no 2º turno)",
   "previsao": "padrão geral nas UFs, sem relação com variáveis de processo, visível também na correlação bruta",
   "o_que_os_dados_mostram": "dentro do prédio 0,001 (2014), 0,021 (2018), 0,021 (2022), 0,083 (2026); bruta −0,166, −0,135, −0,139, +0,025; sobe em 25 de 27 UFs; insensível a posto e modelo (0,019 → 0,080). Em inclinação: +0,009 p.p. de comparecimento por p.p. de fatia em 2022 e +0,044 em 2026. Compatível com mudança de comportamento, mas não há dado nesta base que a confirme nem que a separe de outra causa",
   "sustenta": False},
  {"hipotese": "mudança de comportamento do processo em 2026 (troca de urna, voto tardio, encerramento, cancelamento) associada ao voto",
   "previsao": "alguma correlação dentro do prédio entre voto e essas variáveis acima de 0,02",
   "o_que_os_dados_mostram": "nacional, 2º turno, dentro do prédio: máximo 0,011 (fatia × cancelamento em 2026); demais entre −0,006 e +0,006. Por UF (432 pares UF × pleito × par de variáveis): 37 acima de 0,02 em módulo, 3 deles com mais de 3 erros-padrão (MG fatia × cancelamento +0,025; BA fatia × cancelamento +0,026; CE fatia × voto tardio −0,027), contra 1,2 esperados ao acaso",
   "sustenta": False}
 ],
 "controles": "Pleitos anteriores e 1º turno como réguas (acima). Voto × processo no 1º turno, dentro do prédio: fatia × encerramento 0,018 (2022) e 0,051 (2026); fatia × voto tardio 0,018 e 0,053 — passam de 0,02 no 1º turno de 2026, não no 2º. Correlações brutas (entre prédios) são bem maiores e refletem geografia: fatia × encerramento 0,058 e 0,131; fatia × cancelamento 0,109 e 0,091; fatia × voto tardio 0,016 e 0,052 no 2º turno. Tabela completa por UF em %TEMP%/fech_novos/c609_voto_x_processo.csv.",
 "materialidade": "Não há contagem de votos associada: são correlações de postos de até 0,08 em módulo. Em escala, uma seção 3,3 p.p. acima do seu prédio na fatia de A (um desvio-padrão dentro do prédio) teve em 2026 variação de comparecimento 0,15 p.p. maior que as vizinhas (0,03 p.p. em 2022) — menos de meio eleitor numa seção de 300. Margem nacional do 2º turno de 2026: 4.430.099 votos (lida do fechamento C2-01-D).",
 "o_que_falta": "Perfil do eleitorado por seção (idade, escolaridade) de 2022 e 2026, para testar a composição diretamente em vez de usar o número da seção como proxy; comparecimento por faixa etária nos dois turnos de 2026, para a relação entre fatia de A e variação do comparecimento.",
 "nao_conferido": "Não refiz a matriz de 2018 com as variáveis do log (só as do BU/base). Os sorteios de metades são meus, não os do script (0,023 contra 0,025 publicado). Não investiguei as três correlações por UF acima de 0,02 com mais de 3 erros-padrão (MG, BA, CE). Não testei a hipótese de idade com dado de idade, só com o posto da seção. O gradiente de 2018 pelo posto (+1,86) foi lido de C6-06_numero_da_secao.csv, não refeito.",
 "altera_publicado": False,
 "errata": "(1) A frase 'nenhuma correlação entre voto e troca de urna, voto tardio, encerramento ou cancelamento passa de 0,01 em módulo' vale só dentro do prédio e com uma exceção: fatia de A × cancelamento em 2026 é 0,011 (C6-09_correlacoes_2022_x_2026.csv); as brutas chegam a 0,13. (2) 'Além do ruído de amostragem' é correto, mas a distância entre os 2ºs turnos de 2022 e 2026 (0,133 nas variáveis comparáveis) é metade da distância entre 2018 e 2022 (0,264): não é um afastamento fora do comum entre pleitos. (3) O modelo da urna não explica a mudança das correlações com a habilitação manual."
}
p = Path(r"E:\voto\research\varredura_forense\fechamentos\C6-09-A.json")
p.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
print("gravado", p, p.stat().st_size)
