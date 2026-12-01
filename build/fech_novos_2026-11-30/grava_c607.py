import json
from pathlib import Path
j = {
 "id_sugerido": "C6-07-A",
 "status_final": "EXPLICADO",
 "status_anterior": "EXPLICADO",
 "resumo": "Refiz os quatro coeficientes por caminho próprio (painel montado por consulta DuckDB sobre a base de votos e a data de carga do BU; regressão com efeito fixo de prédio e erro agrupado por prédio em código próprio): −0,238 p.p. (t −16,7) em 2022, +0,280 (t +18,3) em 2026, placebo +0,230 (t +15,7) e −0,260 (t −16,7). Todos batem. Os três testes que faltavam confirmam a leitura. (a) Dentro do prédio a ordem da carga acompanha a numeração: a correlação de postos por prédio tem mediana 0,97 em 2022 e 1,00 em 2026, e é de 0,9 ou mais em 54% e 63% dos prédios com 3 ou mais seções. (b) Com o posto do número da seção na zona como controle (a mesma escala da ordem de carga), o coeficiente da ordem de carga cai para +0,017 (t +1,1) em 2022 e +0,029 (t +1,8) em 2026, e o do número fica em −0,67 (t −39) e +0,58 (t +32); por UF, 12 e 13 das 24 UFs testadas têm |t| > 3 sem o controle e nenhuma com ele. (c) Nos prédios em que a carga foi feita em ordem inversa à numeração (correlação ≤ −0,3; 4.361 prédios em 2022 e 4.307 em 2026) o coeficiente da ordem de carga troca de sinal (+0,19, t +5,0 em 2022; −0,15, t −3,6 em 2026) e o do número mantém o sinal e o tamanho (−0,45, t −11,1; +0,29, t +6,9): o gradiente segue a numeração, não a carga. A parte 'a numeração acompanha a idade do eleitorado' só foi conferida por um indicador fraco (fração de eleitores menores de 18 anos cresce com o número da seção no prédio) e fica como hipótese; ela não é necessária para explicar este achado.",
 "reproducao": {
  "numero_principal": "ordem da carga na zona × variação da fatia de A, dentro do prédio: −0,24 p.p. (t −16,7) em 2022 e +0,28 (t 18,3) em 2026; placebo cruzado +0,23 (t 15,7) e −0,26 (t −16,7)",
  "refeito": "2022: −0,238 (ep 0,014; t −16,7; n 471.981); 2026: +0,280 (ep 0,015; t +18,3; n 499.176); ordem de 2022 × variação de 2026: +0,230 (t +15,7; n 461.175); ordem de 2026 × variação de 2022: −0,260 (t −16,7; n 461.190). Posto do número no prédio: −0,403 (t −39,4) e +0,347 (t +33,4). Dez dias a mais entre carga e pleito: +0,002 (ep 0,009) e −0,042 (ep 0,018).",
  "bateu": True,
  "como": "DuckDB: research/padroes_2t/base_<ano>.parquet (t1_A, t1_B, t2_A, t2_B, voting_place) unida por (uf, municipality, zone, section) a research/varredura_forense/bu/secoes_<ano>-t2.parquet (min(data_hora_carga) com erro IS NULL; nenhuma seção com mais de um valor). Variação = 100·t2_A/(t2_A+t2_B) − 100·t1_A/(t1_A+t1_B). Ordem = posto percentual do instante de carga entre as seções de (uf, municipality, zone), cargas entre 0 e 90 dias antes do pleito. Regressão centrada no prédio (uf, municipality, zone, voting_place), erro-padrão agrupado por prédio, em numpy/pandas próprio (não usei fe_ols do script). O n difere do publicado em 5 seções (471.981 × 471.976; 499.176 × 499.174) porque não exigi log principal para a seção entrar; os coeficientes coincidem até a 3ª casa."
 },
 "artefatos_testados": [
  {"hipotese": "o coeficiente depende de fe_ols ou da montagem do painel do script",
   "teste": "painel e regressão refeitos sem o script",
   "resultado": "quatro coeficientes e estatísticas t iguais aos publicados"},
  {"hipotese": "o instante de carga do BU tem resolução baixa e a ordem é em parte empate",
   "teste": "segundos do carimbo e seções que dividem o mesmo minuto na zona",
   "resultado": "todos os carimbos têm segundo 00 (resolução de minuto); 28,8% (2022) e 30,7% (2026) das seções dividem o minuto com outra da zona e recebem posto médio; isso enfraquece a ordem como medida, não cria o gradiente"},
  {"hipotese": "o posto do número no prédio não é o controle certo (a ordem de carga é medida na zona)",
   "teste": "controle pelo posto do número na zona, sozinho e junto com o posto no prédio",
   "resultado": "só com o posto no prédio sobra um resto (−0,046, t −3,1 em 2022; +0,093, t +5,7 em 2026), que o placebo reproduz com o mesmo tamanho (ordem de 2022 × variação de 2026: +0,074, t +4,7; ordem de 2026 × variação de 2022: −0,048, t −2,9); com o posto do número na zona o resto some (+0,017, t +1,1; +0,029, t +1,8) e com os dois controles fica em +0,027 (t +1,8) e +0,019 (t +1,1)"},
  {"hipotese": "dias entre a carga e o pleito têm efeito próprio",
   "teste": "variação do voto × dias de antecedência, dentro do prédio",
   "resultado": "+0,002 p.p. por 10 dias (t +0,2) em 2022 e −0,042 (t −2,4) em 2026"}
 ],
 "hipoteses": [
  {"hipotese": "a carga segue a ordem das seções; o gradiente é o do número da seção",
   "previsao": "(1) correlação alta, dentro do prédio, entre ordem de carga e numeração; (2) o coeficiente da ordem some com o número como controle; (3) nos prédios carregados em ordem inversa o coeficiente da ordem troca de sinal e o do número não; (4) o placebo cruzado reproduz o efeito",
   "o_que_os_dados_mostram": "(1) correlação de postos por prédio: mediana 0,967 e 1,000; ≥ 0,9 em 53,9% e 63,1% dos prédios; ≤ −0,3 em 7,8% e 7,2%. (2) +0,017 (t +1,1) e +0,029 (t +1,8). (3) prédios com correlação ≤ −0,3: ordem de carga sozinha +0,189 (t +5,0) em 2022 e −0,147 (t −3,6) em 2026; número sozinho −0,450 (t −11,1) e +0,287 (t +6,9); juntos, carga −0,055 (t −1,2) e −0,004 (t −0,1), número −0,478 (t −10,0) e +0,285 (t +6,0). Nos prédios com correlação entre −0,3 e 0,5 (11.834 e 10.475 prédios): carga, com o número no modelo, +0,003 (t +0,2) e +0,057 (t +2,6); número −0,412 e +0,315. (4) confirmado",
   "sustenta": True},
  {"hipotese": "efeito do momento ou da ordem da carga sobre o voto",
   "previsao": "o coeficiente da ordem de carga mantém sinal e tamanho com o número da seção como controle e nos prédios carregados fora da ordem numérica; o placebo com o voto do outro pleito dá zero",
   "o_que_os_dados_mostram": "o coeficiente some com o controle, inverte nos prédios carregados em ordem inversa e o placebo dá o mesmo tamanho com o sinal do outro pleito",
   "sustenta": False},
  {"hipotese": "a numeração da seção no prédio acompanha a idade do eleitorado, e é por isso que o gradiente do número existe e troca de sinal entre 2022 e 2026",
   "previsao": "seções de número mais alto têm eleitorado mais jovem",
   "o_que_os_dados_mostram": "único indicador de idade na base: t1_menores/t1_aptos cresce com o posto do número no prédio (+0,063 p.p., t +28,0 em 2022; +0,028, t +15,2 em 2026, sobre médias de 0,48% e 0,36%). É compatível, mas é um indicador estreito; incluí-lo como controle não altera o coeficiente da ordem de carga (−0,234 e +0,279). A ligação com a idade fica não confirmada",
   "sustenta": False}
 ],
 "controles": "Placebo cruzado refeito (mesmo tamanho, sinal do outro pleito). Por UF (24 UFs com 3.000 ou mais seções): |t| > 3 para a ordem de carga sozinha em 12 UFs em 2022 e 13 em 2026; com o número da seção (posto na zona e no prédio) como controle, nenhuma em nenhum dos dois pleitos (máximo |t| 2,5 na PB em 2022 e 2,6 em AL em 2026). Estratos pela correlação carga × número no prédio, 2022 / 2026, coeficiente da ordem de carga no prédio sozinha: ≥ 0,9: −0,365 / +0,347; 0,5 a 0,9: −0,310 / +0,267; −0,3 a 0,5: −0,062 / +0,101; ≤ −0,3: +0,189 / −0,147.",
 "materialidade": "Nenhum voto atribuível à carga: com o número da seção como controle o coeficiente é de +0,02 a +0,03 p.p. da primeira à última urna da zona, com t abaixo de 2, nos dois pleitos. Para escala, o coeficiente bruto (0,28 p.p. entre os extremos da ordem, dentro do prédio) é uma diferença entre seções do mesmo prédio, não um deslocamento do total; a margem nacional do 2º turno de 2026 é de 4.430.099 votos (lida do fechamento C2-01-D).",
 "o_que_falta": "Perfil do eleitorado por seção (faixa etária) de 2022 e 2026 para confirmar ou não que a numeração acompanha a idade — isso diz respeito ao gradiente do número da seção (C6-06), não a este achado.",
 "nao_conferido": "Não conferi a ligação entre número da seção e idade além da fração de menores de 18 anos. Não refiz os coeficientes 'dentro da zona' nem os dos outros desfechos (comparecimento, habilitação manual, encerramento) do C6-07. Não conferi a data de carga do BU contra a linha de carga do log. A regra de formação da ordem de carga em cada cartório (por local, por seção) não é observável nos dados.",
 "altera_publicado": False,
 "errata": "Sem correção de número. Precisão: o controle pelo posto do número NO PRÉDIO não zera o coeficiente da ordem de carga (sobram −0,05 em 2022 e +0,09 em 2026, que o placebo reproduz); o controle na mesma escala da ordem (posto do número NA ZONA) zera. A frase 'a ordem das seções acompanha a idade do eleitorado' deve ficar como hipótese não confirmada."
}
p = Path(r"E:\voto\research\varredura_forense\fechamentos\C6-07-A.json")
p.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
print("gravado", p, p.stat().st_size)
