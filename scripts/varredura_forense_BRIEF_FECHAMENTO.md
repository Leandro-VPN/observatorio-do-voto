# Fechamento de dossiê com verificação adversarial — instruções comuns

Repositório: E:\voto (Windows). Python: `E:\voto\.venv-report\Scripts\python.exe` com `PYTHONIOENCODING=utf-8` e
`PYTHONPATH=src;scripts` (rodar a partir de E:\voto). Projeto: verificação independente de dados públicos do TSE.
Protocolo: relatorios/verificacoes/varredura_forense/PROTOCOLO.md (leia a parte de dossiês e de status).

O achado que você vai fechar está em relatorios/verificacoes/varredura_forense/registro_de_achados.csv (sep `;`, decimal `,`,
encoding utf-8-sig), na linha cujo `id_sugerido` foi dado na sua tarefa; o esqueleto do dossiê está em
relatorios/verificacoes/varredura_forense/dossies/<id>.md. As colunas `fonte`, `controles`, `hipoteses`, `artefato_excluido`
dizem de onde saiu o número. O código que o produziu está em scripts/varredura_forense_c<camada>.py.

Seu papel é ADVERSARIAL nos dois sentidos: (1) tente derrubar o achado — ache o erro de parser, de junção, de definição, de
unidade, de fuso, de universo, a seção agregada, o dado de outro turno; (2) tente derrubar também a explicação benigna —
uma hipótese só vale se fizer uma previsão que os dados confirmam e que as hipóteses rivais não fazem. Não confirme nada
por plausibilidade. Refaça o número principal do zero, por um caminho independente do script (consulta DuckDB sua sobre
os dados de origem), e diga se bateu.

Regras:
- Somente leitura. O ÚNICO arquivo que você grava é o JSON de saída indicado na tarefa (scripts auxiliares seus vão na pasta
  temporária do sistema, não no repositório).
- Sem rede. Sem ler pacotes de log/BU em massa: use os parquets e CSVs já consolidados (por exemplo
  research/varredura_forense/logs/logs_<pleito>.parquet, uma linha por log; research/varredura_forense/bu/secoes_<pleito>.parquet;
  research/bu/<pleito>/<UF>_<CARGO>.parquet; relatorios/...). Se precisar abrir pacotes de log, no máximo 30. O disco é um HD
  lento e há outro processo pesado rodando: DuckDB com `SET memory_limit='3GB'; SET threads=2`, leia só as colunas necessárias.
- Linguagem neutra e descritiva. Nunca "fraude", "manipulação", "suspeita". Sinalização não é acusação; nada aqui indica
  irregularidade por si só.
- Só afirme número que você mesmo calculou ou leu, e diga de qual arquivo/coluna. Diga explicitamente o que NÃO conseguiu
  conferir.
- Status final é um de: EXPLICADO (causa identificada e confirmada por previsão testada), ARTEFATO (erro de método/dado do
  próprio estudo), PLAUSIVEL-EXPLICAVEL (explicação benigna compatível, não confirmada), INEXPLICADO (nenhuma explicação
  compatível com os dados disponíveis), NAO_TESTAVEL (falta dado). Seja conservador: na dúvida entre dois, o menos conclusivo.

Saída: grave research/varredura_forense/fechamentos/<id_sugerido>.json (UTF-8, indent 1, ensure_ascii False):
{
 "id_sugerido": "...", "status_final": "...", "status_anterior": "...",
 "resumo": "<4 a 8 frases: o que foi refeito, o que bateu, o que explica ou não explica>",
 "reproducao": {"numero_principal": "...", "refeito": "...", "bateu": true|false, "como": "<consulta ou passos, com arquivos e colunas>"},
 "artefatos_testados": [{"hipotese": "...", "teste": "...", "resultado": "..."}],
 "hipoteses": [{"hipotese": "...", "previsao": "...", "o_que_os_dados_mostram": "...", "sustenta": true|false}],
 "controles": "<outros pleitos/UFs/placebo com a mesma regra, com números>",
 "materialidade": "<quantos votos, no máximo, o padrão envolve, e contra qual margem>",
 "o_que_falta": "<dado externo que resolveria>",
 "nao_conferido": "<o que você não conseguiu verificar>",
 "altera_publicado": false, "errata": ""
}
Para um grupo de achados do mesmo tipo, grave um JSON por id_sugerido (o resumo pode repetir a parte comum).
No relatório final para quem te chamou: status final de cada achado, o número refeito e se bateu, a evidência decisiva em
uma ou duas frases, e o que não foi conferido.
