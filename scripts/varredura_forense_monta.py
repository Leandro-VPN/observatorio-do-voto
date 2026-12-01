"""Monta research/varredura_forense/resultados/<camada>.json (entrada de scripts/varredura_forense_registro.py) a partir de:
  - resumos atuais das camadas (relatorios/verificacoes/varredura_forense/C?/C?_resumo.json) — status e números de agora;
  - tabulação das checagens dependentes das passadas (POS/POS_resumo.json), que substitui o "nao_feita" antigo;
  - achados gerados pelos scripts (C4, C7, C8) e, onde o script não gera achado (C1, C2, C3), os achados da rodada de
    05/11 (research/varredura_forense/resultados_anteriores), com as correções desta rodada (PATCH) — cada correção
    está anotada em build/referencias_anteriores.txt;
  - C5: research/varredura_forense/sintese/c5_resultado.json (síntese dos CSVs da C5);
  - achados novos desta rodada (NOVOS).
O texto 'resultado_resumo' antigo só é mantido nas checagens cujos números foram conferidos iguais; nas que mudaram vale
o texto de TEXTO_NOVO. Tudo descritivo: sinalização não é acusação."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REL = ROOT / 'relatorios' / 'verificacoes' / 'varredura_forense'
ANT = ROOT / 'research' / 'varredura_forense' / 'resultados_anteriores'
OUT = ROOT / 'research' / 'varredura_forense' / 'resultados'
T2X = ROOT / 'research' / 'integridade' / 'resultado_t2_demais_ufs'
MES = ROOT / 'research' / 'varredura_forense' / 'mesarios'
RODADA = 'Rodada de 27/11/2026: '

TEXTO_NOVO = {
    'C6-03': 'Modelo da urna contra as vizinhas do mesmo prédio, país inteiro, 2º turno de 2022 e de 2026 (referência UE2020; cerca de 10,7 mil '
             'e 8,5 mil prédios com mais de um modelo). Variação do voto entre os turnos: de −0,15 a −0,18 p.p. nos modelos antigos em 2022 e de '
             '−0,11 a −0,14 em 2026, com erro-padrão de 0,11 a 0,16; o placebo (o modelo de um pleito contra o voto do outro pleito nas mesmas '
             'seções) dá a mesma ordem de grandeza. UE2022 − UE2020: 0,01 ± 0,02. Habilitação manual: +1,0 a +7,9 p.p. nos modelos antigos em '
             '2022 e +2,9 a +4,1 em 2026, com placebo de −0,4 a −0,5 (segue a urna, não o lugar).',
    'C6-06': 'Número da seção nos quatro pleitos presidenciais, com efeito fixo de prédio. Paridade: 20 testes, maior |t| 2,7, nenhum efeito '
             'acima de 0,03 p.p. Ordem no prédio (do menor ao maior número): a variação do voto entre os turnos tem gradiente em todos os '
             'pleitos, com sinal que muda (+0,45 em 2014; +1,86 em 2018; −0,40 em 2022; +0,35 em 2026 p.p.); o comparecimento cai de 0,7 a 1,0 '
             'p.p. e a habilitação manual de 1,5 a 2,1 p.p. do menor ao maior número. Seções novas: 104.315, 34.194 e 37.983.',
    'C6-07': 'Calendário da carga pelo BU: mediana de 38 dias antes do pleito em 2022 e 31 em 2026; carga no próprio dia em 28 e 5 seções. '
             'Dias entre a carga e o pleito contra o voto, dentro do prédio: 0,00 ± 0,01 p.p. por 10 dias em 2022 e −0,04 ± 0,02 em 2026. Ordem '
             'da carga na zona contra a variação do voto: −0,24 p.p. em 2022 e +0,28 em 2026 (|t| de 17 a 18), mas a ordem de carga de um '
             'pleito "explica" com a mesma força a variação do voto do outro pleito nas mesmas seções (+0,23 e −0,26): a carga segue a ordem '
             'das seções, e o gradiente é o do número da seção (C6-06).',
    'C6-08': 'Forma do resíduo da seção contra o prédio nos quatro pleitos. Dispersão robusta (phi): 1,23 em 2014, 1,04 em 2018, 0,43 em 2022 e '
             '0,46 em 2026, parecida nos três tercis de tamanho. Caudas além de 4 desvios robustos por 10 mil seções: 8,0; 23,9; 3,2; 4,8 '
             '(referência normal 0,6). Distância KS entre pleitos por UF, depois de padronizar cada UF: mediana de 0,009 a 0,013 e máximo de '
             '0,043; o par 2022×2026 é o mais parecido.',
    'C6-09': 'Correlações de postos entre resultado e processo no 2º turno de 2022 e de 2026. Dentro do prédio, nenhuma correlação entre voto '
             '(fatia ou variação) e troca de urna, voto tardio, encerramento ou cancelamento passa de 0,011 em módulo nos dois pleitos (as '
             'brutas, sem tirar o prédio, chegam a 0,13). A distância entre as matrizes dos dois pleitos (0,153 dentro do prédio) é 6 vezes a '
             'distância entre duas metades do mesmo pleito (0,025), mas essa régua só mede ruído de amostragem: entre 2018 e 2022 a mesma '
             'distância é 0,264 e entre o 1º e o 2º turno do mesmo ano passa de 1,1. As maiores mudanças dentro do prédio são fatia de A × '
             'variação do comparecimento (0,02 para 0,08) e variação do voto × habilitação manual (0,04 para −0,02).',
    'C6-10': 'Vínculo de seção entre pleitos presidenciais pela chave, pelo local e pelo eleitorado. Mantidas: 66,9% (2014→2018), 81,3% '
             '(2018→2022) e 87,6% (2022→2026); UFs com menos mantidas: AM 30,8%, MA 64,2% e AP 62,6% (fora o exterior). A persistência do '
             'desvio da seção em relação ao prédio é maior nas mantidas (0,39; 0,56; 0,71) que nas realocadas (0,21; 0,38; 0,53).',
    'C6-11': 'Resíduo de presidente e de governador na mesma seção, nas 15 combinações de UF e pleito com 2º turno de governador (2014, 2018 e '
             '2022). A correlação entre os dois resíduos vai de −0,44 a +0,15 (o sinal depende de qual finalista é tomado como referência) e a '
             'dos módulos de 0,00 a 0,18. Seções extremas nos dois cargos: 81, contra 15 esperadas se os resíduos fossem independentes e 44 a 53 '
             'com uma referência que respeita a dependência e as caudas observadas; o excesso que sobra está em RJ e MG de 2018. Nas 28 de 2022 '
             'nenhuma teve troca de urna no dia (1,1% nas demais).',
    'C6-12': 'Postos das UFs entre pleitos: a variação do comparecimento entre os turnos e a habilitação manual são estáveis (Spearman de 0,68 '
             'a 0,83); a dispersão do resíduo só é estável de 2022 para 2026 (0,59); a cauda não é estável em nenhum par (−0,10 a 0,04). A '
             'mudança da habilitação manual de 2022 para 2026 acompanha a mudança na fração de urnas antigas da UF (0,57); a da dispersão e a '
             'da cauda não (0,11 e 0,08).',
    'C6-13': 'Troca de urna no dia: 5.550 seções em 2022 (1,18%) e 1.972 em 2026 (0,40%); boletim por equipamento de recuperação: 79 e 15. '
             'Contra as vizinhas do mesmo prédio, a variação do voto entre os turnos difere em −0,02 ± 0,03 p.p. (2022) e −0,05 ± 0,05 (2026), e '
             'a fatia do 1º turno, antes da troca, em +0,07 ± 0,06 e −0,03 ± 0,10. No processo: +1,6 a +2,8 p.p. de votos depois das 17h, +1,0 a '
             '+1,8 minuto no encerramento, +0,5 a +0,8 p.p. de habilitação manual. Com RED o encerramento fica 33 e 44 minutos mais tarde.',
    'C1-01': 'Universos de seções por estudo refeitos sobre o re-download: BUs no HD por pleito 471.908 / 471.984 / 478.025 / 97.391 / '
             '499.176 / 499.178; diferenças por seção 18.088 (18.090 na rodada anterior: a seção SP 64777/395/298 de 2026-t2 agora tem log); '
             '232 combinações sem comparação, iguais por família.',
    'C1-10': 'Membros fora do padrão nos zips. No 2º turno de 2026 o diretório central dos 28 zips oficiais foi lido: 221 membros fora dos cinco '
             'tipos = 28 leiame.pdf, 116 do sistema de apuração no exterior (29 seções) e 77 arquivos "<identificador>.id" de 47 bytes em 19 UFs, '
             'cujo nome é o identificador da seção no sistema de resultados e contém "-bu" ou "-log" (61 de 61 conferidos nas 14 UFs com captura). '
             'Nos outros cinco pleitos o resíduo é 0.',
    'C1-14': 'Controle presidente × governador idêntico ao anterior fora do MA; o MA agora é testável (2018-t1 66 de 15.830; 2022-t1 189 de '
             '16.423; 2026-t1 171 de 18.093; 2014-t1 0 de 15.463). A quarentena regional (11 linhas) não foi refeita: a pasta não está no disco.',
    'C2-01': 'Oito seções de 2026-t2 com log ≠ BU reexaminadas: 4 explicadas, 2 artefatos do leitor antigo, 2 não testáveis (pacote publicado '
             'sem o log de uma urna intermediária). A seção SP 64777/395/298, antes sem log, agora tem log e ele bate com o BU.',
    'C2-09': 'A comparação leitura externa × aninhada não pôde ser repetida pelo script (o cache do leitor antigo se perdeu). Pela base de logs '
             'da varredura: 157.236 votos de 2026-t2 estão em logs aninhados, em 1.430 seções (rodada de 05/11: 153.055 em 1.411, sem 3 seções do exterior e 14 cujo log externo não tem votos; antes da correção do leitor em 30/11: 156.721 em 1.428); o log externo '
             'nunca conta mais que o total. Nenhum logd.dat aninhado tem hash próprio no manifesto; 1.062 de 1.062 pacotes externos conferem.',
    'C2-12': 'Zips assimétricos 30 (32 antes); urnas faltantes identificadas 118 (119): log 76, BU 20, assinatura 20, RDV 2 (3 antes: a urna '
             'MA 07846/74/228 de 2026-t1 agora tem RDV no zip).',
    'C2-14': 'Assinatura × emissão × encerramento × recebimento em 1.485.885 urnas (1.112.839 antes; a diferença é o 2º turno de 2026 completo). '
             'Assinatura antes da emissão 0; antes do encerramento 1 (relógio em 2009); fora do dia 13; depois de recebido 58 (37 antes; os 21 '
             'novos são do PA em 2026-t2); medianas por pleito iguais.',
    'C3-02': 'Em 1.974.091 urnas assinadas, a assinatura veio antes da emissão em 0 e antes do encerramento em 1. O recebimento veio antes da '
             'assinatura em 51: os 30 já conhecidos (1 / 11 / 9 / 3 / 6 por pleito) e 21 de 2026-t2, todos no PA (12 em Jacareacanga), de 0,03 a '
             '3,02 min. Em outubro o 2º turno era amostra e tinha 0.',
    'C3-15': 'Recebidos antes das 19h: 1.696 (775 do exterior, 921 no Brasil); recebidos antes do encerramento: 3 (Jacareacanga-PA). Oito UFs com '
             'primeiro recebimento depois das 21h. Na captura atual do sistema de resultados (novembro) há 401.868 seções "Totalizada" e 1 '
             '"Recebida"; 1 hash_time antes do encerramento (PA 4057/16/19, 0,47 min). As 149 seções com hash_time entre 09h e 10h da captura de '
             '26/10 não aparecem mais; aquela captura se perdeu e não pode ser reexaminada.',
    'C7-13': 'BWEB sem chave duplicada em todos os pleitos, exceto prefeito 2012-t2, em que toda linha aparece duas vezes com os mesmos votos '
             '(572.032 linhas para 286.016 chaves; 557.120 / 278.560 antes — o MA agora está no disco). Stems de BU sem repetição nos seis pleitos.',
    'C8-02': 'Geração da urna e faixa de série dentro do prédio: nenhum efeito sobre o resultado nos três pleitos. A parte de contingência de '
             '2022-t2 usa a marca dos bins refeitos (todos os logs da seção) e por isso os números diferem dos de 05/11 (estatística por faixa de '
             'série 10.170 contra 9.568); a direção é a mesma. Prédios mistos por geração em 2022-t2: 157 (156 antes).',
    'C8-04': 'Scan de processo no 2º turno. Habilitação manual (1.964 grupos acima em 2026, 1.337 também em 2022), encerramento ≥ 19h (50) e votos '
             'após 17h (64): idênticos à rodada anterior. Contingência: 62 grupos em 2026 e 227 em 2022 (53 e 241 antes), porque a marca de '
             'contingência dos bins refeitos vem de todos os logs da seção; nenhuma zona com |t| ≥ 4 no resíduo, como antes.',
    'C8-11': 'As 152 exceções de relógio cruzadas com CEFT e integridade: mesmas classes (troca 74, carga no dia 58, recebimento antes da urna 11, '
             'fora da data 5, sem CEFT 3, relógio 1). Assinatura fora do dia: 10 (13 antes: as 3 de 2026-t2 não estavam na amostra de outubro e '
             'têm assinatura no dia).',
}

MOTIVO_NOVO = {
    'C1-10': 'nomes dos membros de 2026-t2 lidos do diretório central dos zips oficiais em 27/11 (C1-10_2026t2_outros_nomes.csv); os nomes dos '
             'membros "sa" fora das 11 UFs nos outros pleitos continuam só como contagem',
}



def _mil(x):
    return f'{int(x):,}'.replace(',', '.')


def mais_c3_06(nums):
    """Acréscimo ao texto da C3-06: teste ajustado por tamanho de cédula e geração da urna (27/11/2026)."""
    a = (nums or {}).get('ajuste_cedula_e_geracao')
    if not isinstance(a, dict):
        return ''
    taxas = '; '.join(f'{k} {100 * v:.3f}%'.replace('.', ',') for k, v in a['taxa_base_por_geracao'].items())
    return (f"Acréscimo de 27/11/2026 — a régua única de 23 s compara cédulas de tamanhos diferentes: o tempo de cabine cobre a cédula inteira e "
            f"{_mil(a['eleitores_de_um_cargo_so'])} eleitores, em {_mil(a['secoes_com_eleitor_de_um_cargo_so'])} seções, votaram em um cargo só (pelo BU). "
            f"Descontando esses eleitores e usando a taxa de base da geração da urna, medida nas seções sem eleitor de um cargo só ({taxas}), ficam "
            f"acima do limiar {a['secoes_bh_ajustado']} das {a['secoes_bh_regua_unica']} seções, com {a['atendimentos_abaixo_aj_nas_secoes_bh_ajustado']} "
            f"atendimentos de cédula completa abaixo do piso (5 ou 6 por seção, em cerca de 300); nenhuma seção nova entra. O desconto supõe que todo "
            f"eleitor de um cargo só fica abaixo do piso (nos 8 logs relidos no fechamento, 492 de 493). Arquivo: C3-06_secoes_acima_bh_ajustado.csv.")


def mais_c8_03(nums):
    """Acréscimo ao texto da C8-03: nulo por permutação dentro do prédio (27/11/2026)."""
    n = nums or {}
    if 'bh_nulo_no_predio_5pct_rejeicoes' not in n:
        return ''
    tc = n.get('turno_controle_ordem') or {}
    sa = {k: v for k, v in tc.items() if k.endswith(' share_a')}
    fica = [k.replace(' share_a', '') for k, v in sa.items() if v.get('bh_controle_no_predio')]
    return (f"Acréscimo de 27/11/2026 — além da permutação do atributo dentro da zona, o teste foi refeito com a permutação dentro do prédio, que "
            f"é o teste condicional sob efeito fixo de prédio. O efeito vai em sentidos opostos nas duas estatísticas. No coeficiente do turno da "
            f"carga × fatia de A com controle da ordem da seção, o nulo da zona era otimista: {sum(v['bh_controle'] for v in sa.values())} de "
            f"{len(sa)} UF-pleitos acima do limiar com ele e {len(fica)} com o nulo do prédio ({', '.join(fica)}). Na estatística entre níveis do "
            f"atributo (data, turno e máquina × seis desfechos), o nulo da zona era conservador: {n.get('bh_predio_5pct_rejeicoes')} testes acima "
            f"do limiar (BH a 5%) com ele e {n['bh_nulo_no_predio_5pct_rejeicoes']} com o nulo do prédio"
            + (f" ({'; '.join(f'{k}: {v}' for k, v in n.get('bh_nulo_no_predio_por_familia', {}).items())})" if n.get('bh_nulo_no_predio_por_familia') else '')
            + ". Essa estatística não controla a ordem da seção no prédio; os achados continuam contados pelo nulo da zona, e os dois valores-p "
            "ficam no CSV." + _mistos(n, 'bh_mistos_5pct_rejeicoes', 'bh_mistos_por_familia', n.get('bh_mistos_e_no_predio_em_comum'))
            + (" Nos testes de resultado (turno e dia da carga × fatia de A) essa estatística não controla a ordem da seção no prédio. "
               "Placebo de 30/11/2026, com a mesma estatística: o turno da carga de um pleito contra a fatia de A do outro pleito, nas mesmas "
               "seções, passa de p 0,01 em 9 de 22 UF-pleitos (o teste real, em 12 de 22; 5 em comum) — a estatística reage a diferenças entre "
               "seções anteriores à carga, mas não caso a caso; a explicação caso a caso é a do fechamento do C8-03-A3 (quando a seção muda de "
               "turno de carga entre dois pleitos, o voto não acompanha). Em RJ 2026-t1 a estatística cai de 34 para 1,6 quando ficam só as "
               "seções que existiam em 2022. Dia da carga × fatia de A (3 de 22) não tem fechamento próprio. Arquivo: "
               "C8-03_placebo_carga_x_voto_do_outro_pleito.csv." if 'bh_mistos_5pct_rejeicoes' in n else ''))


def _mistos(n, chave, chave_lista, em_comum=None):
    """Frase sobre a estatística calculada só com os prédios mistos (30/11/2026); vazia se a rodada é anterior."""
    if chave not in n:
        return ''
    lista = n.get(chave_lista)
    if isinstance(lista, dict):
        lista = [f'{_legivel(k)}: {v}' for k, v in lista.items()]
    return (f" Acréscimo de 30/11/2026 — os fechamentos apontaram que essa soma de quadrados tem pouca potência, porque inclui as seções "
            f"dos prédios com um único nível do atributo, que só acrescentam ruído. Refeita só com as seções dos prédios mistos e permutação "
            f"dentro do prédio: {n[chave]} de {n.get('testes_predios_mistos')} testes acima do limiar (BH a 5%)"
            + (f" ({'; '.join(lista)})" if lista else '')
            + (f"; {em_comum} deles também passavam com a estatística anterior e o nulo do prédio" if em_comum is not None else '') + '.')


NOMES = {'dia_carga': 'dia da carga', 'turno_carga': 'turno da carga', 'maquina': 'máquina de carga', 'share_a': 'fatia de A',
         'manual_share': 'habilitação manual', 'contingencia': 'contingência', 'troca_ceft': 'troca no CEFT', 'late_share': 'voto tardio',
         'close_min': 'encerramento', 'geracao': 'geração', 'bloco_serie': 'faixa de série', 'res_pp_M1': 'resíduo', '2026-t2_amostra': '2026-t2'}


def _legivel(k):
    for a, b in NOMES.items():
        k = k.replace(a, b)
    return k.replace(' x ', ' × ').replace('/', ' × ')


def mais_c8_02(nums):
    n = nums or {}
    if 'bh_mistos_5pct_rejeicoes' not in n:
        return ''
    lista = n.get('bh_mistos_5pct_lista') or []
    de_resultado = [x for x in lista if 'res_pp' in x or 'share_a' in x]
    extra = _mistos({**n, 'bh_mistos_5pct_lista': None}, 'bh_mistos_5pct_rejeicoes', 'bh_mistos_5pct_lista').strip()
    extra = extra[:-1] + (', todos de processo (habilitação manual, contingência, encerramento, voto tardio); nenhum de resultado.'
                          if not de_resultado else f'; de resultado: {"; ".join(_legivel(x) for x in de_resultado)}.')
    r = n.get('resultado_predios_mistos')
    if r:
        extra += ' Resultado × geração e faixa de série nos prédios mistos, valor-p: ' + '; '.join(
            f'{_legivel(k)} {v:.3f}'.replace('.', ',') for k, v in r.items()) + '.'
    return extra


def mais_c8_09(nums):
    n = nums or {}
    res = {k: v for k, v in n.items() if isinstance(v, dict) and k.split('/')[-1] in ('res_pp', 'share_a')}
    if not res or 'bh_5pct_rejeicoes' not in n:
        return ''
    return ("Correção de 30/11/2026 — o nulo da autocorrelação permutava só o desfecho e mantinha a marca de \"prédios diferentes\" nas "
            "posições reais, o que o deixava centrado abaixo de zero. Agora a permutação leva a seção inteira (desfecho e prédio). Com o nulo "
            f"corrigido: {n['bh_5pct_rejeicoes']} de {n.get('testes')} testes acima do limiar (BH a 5%); resultado, valor-p: "
            + '; '.join(f"{k.split('/')[0]} {v['p_perm_rho']:.3f}".replace('.', ',') for k, v in res.items()) + '.')


def mais_c8_10(nums):
    n = nums or {}
    c = n.get('close_min_2026t2')
    sp = {k.replace('close_min ', ''): v for k, v in (n.get('spearman_zonas') or {}).items() if k.startswith('close_min ') and 'P2026b' in k}
    if not c or not sp:
        return ''
    return ("Correção de 30/11/2026 — o encerramento do 2º turno de 2026 entrava como o indicador \"encerrou às 19h ou depois\"; agora "
            f"entra em minutos, como nos outros pleitos ({_mil(c['secoes'])} seções das 11 UFs; mediana {str(c['mediana_min']).replace('.', ',')} "
            f"min depois das 17h, {_mil(c['secoes_19h_ou_depois'])} seções às 19h ou depois). Correlação por zona com os outros pleitos: "
            + '; '.join(f"{k.replace('x', ' × ').replace('_nacional', '')} {v:+.2f}".replace('.', ',') for k, v in sp.items()) + '.')


def mais_c3_08(nums):
    n = nums or {}
    cl = n.get('primeiro_voto_ge9h_classes')
    if not cl:
        return ''
    return (f"Correção de 30/11/2026 — a regra do primeiro voto às 9h ou depois passou a usar a hora de Brasília (a votação abre às 8h de "
            f"Brasília no país inteiro; pelo relógio local a regra incluía Fernando de Noronha e deixava de fora parte de AM, MT, RO e MS): "
            f"{n['primeiro_voto_ge9h_brasilia']} seções ({n['primeiro_voto_ge9h_local']} pelo relógio local), das quais "
            f"{cl.get('abertura às 9h ou depois', 0)} com abertura às 9h ou depois, {cl.get('troca de urna ou contingência', 0)} com troca de urna "
            f"ou contingência e {cl.get('nenhuma das duas', 0)} sem nenhuma das duas; destas, {n['primeiro_voto_ge9h_nenhuma_espera_gt60']} com mais "
            f"de 60 min entre a abertura e o primeiro voto. Arquivo: C3-08_primeiro_voto_apos_9h_brasilia.csv.")


MAIS = {'C3-06': mais_c3_06, 'C3-08': mais_c3_08, 'C8-02': mais_c8_02, 'C8-03': mais_c8_03, 'C8-09': mais_c8_09, 'C8-10': mais_c8_10}

TEXTO_POS = {
    'C3-04': 'Linha do tempo extraída de todos os logd.dat dos seis pleitos (2.600.865 logs), inclusive os aninhados. Em 2026-t2, votos do log = comparecimento do BU em 499.172 seções e diferente em 6; nenhuma seção sem pacote (antes da correção do leitor em 30/11: 499.169, 7 e 2).',
    'C3-05': 'Intervalos entre votos tabulados por log nos seis pleitos (mínimo, P5, mediana, intervalos < 30 s, sequências rápidas, mudança de ritmo).',
    'C3-10': 'Relógio em todas as linhas de todos os aplicativos. No dia do pleito: logs com retrocesso 144 / 35 / 42 / 7 / 106 / 51 e com linha de '
             'outro dia depois da abertura 21 / 3 / 2 / 0 / 1 / 0 (2022-t1 … 2026-t2). Contando todas as datas do log (preparação da urna incluída), 39% a 54% '
             'dos logs têm algum retrocesso de relógio.',
    'C6-05': 'Cabeçalho técnico (modelo, versão, UEFI, mídia e código de carga, impressora, 3º campo) extraído de todos os logs dos seis pleitos.',
    'C3-12': 'Modelo e 3º campo por seção. Séries (2024 e 2026) que aparecem em mais de uma seção: 5 / 72 / 4 / 337; sem marca de contingência: 0 / 56 / 2 / 140.',
    'C8-07': 'Tabela modelo × versão × UEFI por pleito: uma única versão de aplicação por pleito (8.26 em 2022, 9.30 em 2024, 10.23 em 2026).',
    'C3-16': 'Frequência de base de linhas de erro e alerta e de mensagens de erro durante a votação, por pleito.',
    'C7-08': 'SHA-256 de cada logd.dat nos seis pleitos. O mesmo arquivo contado como log de duas seções: 1 / 1 / 0 / 0 / 0 / 0 (antes da correção do leitor em 30/11: 1 / 3 / 0 / 0 / 0 / 2). Logs de outra seção '
             'embalados no pacote: 1.357 / 2.273 / 847 / 185 / 678 / 887.',
    'C8-06': 'Taxas nacionais de habilitação por tipo e de atendimentos com 4 tentativas de digital, por pleito.',
    'C2-02': 'A taxonomia de habilitação do log (biométrica, manual, sem biometria) é igual aos três campos de habilitação do BU em 100% das seções '
             'comparáveis de 2026 (497.886 no 1º turno e 497.891 no 2º); o BU do exterior (1.281 seções) não traz esses campos.',
    'C2-10': 'Invariantes estruturais de todos os BUs binários: 0 erros de leitura e 0 stems repetidos em 2.517.662 BUs; BU × referência por seção '
             'igual em todas as comparáveis, exceto 1 (MA 7315/23/354, 2024-t1, "Urna Anulada"). Em 2026-t1 a soma do senador é o dobro do '
             'comparecimento (duas vagas).',
    'C6-04': 'Tipo de urna, versão, número interno, flash de carga, data e código de carga extraídos de todos os BUs. Urnas de reserva por pleito: '
             '10.069 / 17.947 / 5.872 / 1.159 / 3.033 / 5.712.',
    'C4-06': 'BU do sistema de resultados × BU dos dados abertos em 2026-t2 (14 UFs): 401.869 iguais byte a byte, 0 diferentes.',
    'C7-10': 'Os dois canais de 2026-t2 trazem o mesmo BU em 401.869 seções; nenhum BU repetido em outra seção nos 499.178 dos dados abertos.',
    'C3-11': 'Ordem interna do BU (carga, abertura, encerramento, emissão) sem falha nos 499.178 BUs de 2026-t2 (27 UFs e exterior).',
}

# correções nos achados de 05/11 (C1, C2, C3): campo -> valor; 'efeito+' acrescenta ao texto antigo
PATCH = {
    'C1-A03': {'efeito+': 'o MA de 2012-t2 agora está no disco (14.912 linhas, 7.456 chaves) e mostra o mesmo padrão: 572.032 linhas para '
                          '286.016 chaves no total das 10 UFs.'},
    'C1-A04': {'efeito+': 'o MA agora é testável: 2018-t1 66 de 15.830 seções, 2022-t1 189 de 16.423, 2026-t1 171 de 18.093, 2014-t1 0 de 15.463; '
                          'mesmo sinal das outras UFs.'},
    'C1-A08': {'efeito+': 'não refeita: a pasta storage-regional/quarantine não veio no re-download; vale o registro de 05/11.'},
    'C1-A10': {'efeito+': 'a seção SP 64777/395/298 agora tem log (veio no re-download): bins 499.178; ultimo_voto 497.895 '
                          '(sem 1.281 do exterior, RJ 58696/27/139 e SP 64777/393/312).'},
    'C2-01-E': {'status_sugerido': 'EXPLICADO',
                'efeito+': 'o log da seção passou a existir no zip publicado; relido, bate com o BU. O manifesto assinado já listava o arquivo.',
                'hipoteses': ['arquivo incluído no zip depois da primeira publicação (republicação do pacote de dados abertos)']},
    'C2-09-A': {'efeito+': 'pela base de logs da varredura, refeita em 30/11: 157.236 votos em logs aninhados, em 1.430 seções (a diferença para '
                           'a conta de 05/11 é de cobertura: exterior e seções cujo log externo não tem votos); 0 de 2.025 logd.dat aninhados com hash próprio no manifesto; 1.062 de 1.062 pacotes externos ok.'},
    'C2-12-B': {'efeito+': 'a urna MA 07846/74/228 de 2026-t1, uma das 3 sem RDV, agora tem RDV no zip, no manifesto, com hash e assinatura ok; '
                           'ficam 2 sem RDV (2022-t1).'},
    'C2-14-A': {'efeito+': 'com o 2º turno de 2026 completo: 1.485.885 urnas comparáveis, 0 assinaturas antes da emissão, 1 antes do encerramento, '
                           '13 fora do dia, 58 depois de recebidas, 1.100 exceções listadas.'},
    'C3-A01': {'efeito+': 'correção de redação: os "243 votos após as 17h" valem para um subconjunto; nas 6.342 seções que encerraram às 19h ou '
                          'depois há 4.564 votos depois das 17h (em 3.015 seções) e 13 depois das 19h; 3.327 não tiveram voto depois das 17h '
                          '(conferido no BU e na base de logs).'},
    'C8-02-A2': {'artefato_excluido': 'mesmo desenho nos três pleitos; com efeito fixo de prédio a diferença na habilitação manual continua '
                                      '(+4,6 p.p. em 2022-t2 e +2,9 p.p. em 2026-t1, medida no fechamento): segue a urna, não o prédio'},
    'C7-02-2026': {'materialidade_max': 596952,
                   'efeito+': 'referência sem modelo: pares iguais em tudo menos por 1 eleitor apto de diferença são 2.358, cuja metade (1.179) é o '
                              'esperado para diferença zero — observado 1.178. As 2.344 seções em par têm BUs e logs distintos. A materialidade '
                              'máxima passa a somar o comparecimento das seções distintas (596.952), não por par.'},
    'C8-04-A4': {'efeito+': 'dos 50 grupos, 30 têm excesso (21 zonas, 4 microrregiões, 5 mesorregiões) e 20 são mesorregiões abaixo da média. '
                            '6.342 seções encerraram às 19h ou depois, 6.244 entre 19h00 e 19h10; 4.564 votos depois das 17h nelas.'},
    'C3-A06': {'efeito+': 'com o teste ajustado por tamanho de cédula (desconta os eleitores de um cargo só, pelo BU) e pela taxa de base da '
                          'geração da urna, ficam acima do limiar 7 das 247 seções (5 em Salvador-BA, 2 em SP), com 37 atendimentos de cédula completa '
                          'entre 15 e 22 s; nenhuma seção nova entra (C3-06_secoes_acima_bh_ajustado.csv).'},
    'C3-A02': {'efeito+': 'com o 2º turno de 2026 completo são 51 urnas: as 30 anteriores e 21 do PA em 2026-t2 (12 em Jacareacanga, zona 102), '
                          'de 0,03 a 3,02 min.'},
    'C3-A07': {'titulo': 'hash_time do sistema de resultados anterior ao encerramento em 149 seções do PA e do PE na captura de 26/10 — não reproduzível',
               'efeito+': 'na captura atual (novembro) todas essas seções estão "Totalizada" com hash_time depois das 17h; resta 1 seção com '
                          'hash_time 0,47 min antes do encerramento (PA 4057/16/19). A captura de 26/10 se perdeu com o disco antigo.',
               'dados_externos': 'histórico de estados (Recebida → Totalizada) e significado oficial de hash_time no sistema de resultados do TSE'},
    'C3-A09': {'efeito+': 'a passada completa mede agora todos os pleitos: logs com retrocesso do relógio no dia 144 / 35 / 42 / 7 / 106 / 51 '
                          '(2022-t1 … 2026-t2), em todas as linhas e aplicativos (lista em POS-C3-10).'},
}


def _ch(d):
    ch = d.get('checagens', {})
    return {x['id']: x for x in ch} if isinstance(ch, list) else {k: v for k, v in ch.items() if isinstance(v, dict)}


def _rel(p):
    p = str(p).replace('\\', '/')
    for pre in ('E:/voto/', 'F:/votos/'):
        if p.startswith(pre):
            return p[len(pre):]
    return p


def t2_demais_ufs():
    """Extensão: integridade de 2026-t2 nas UFs fora da conferência de outubro (scripts/integridade_t2_local.py)."""
    fs = sorted(T2X.glob('segundo_turno_2026_*.parquet'))
    if not fs:
        return None
    d = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)

    def n(c):
        return int(d[c].eq(True).sum()) if c in d else 0
    return {'ufs': len(fs), 'urnas': len(d), 'manifesto_ok': n('manifest_ok'), 'cadeia_ok': n('cadeia_ok'), 'log_no_hd': n('log_local'),
            'log_hash_ok': n('log_hash_ok'), 'log_assinatura_ok': n('log_assinatura_ok'), 'bu_hash_ok': n('bu_hash_ok'),
            'bu_assinatura_ok': n('bu_assinatura_ok'), 'com_erro': int(d['erro'].notna().sum()) if 'erro' in d else 0}


def c1_08():
    """C1-08: verificação offline manifesto × log × BU nas UFs fora da integridade por zip (scripts/integridade_local.py e
    scripts/integridade_t2_local.py). 'feita' só quando toda pasta de assinatura não vazia tem resultado."""
    import os
    loc = ROOT / 'research' / 'integridade' / 'resultado_local_demais_ufs'
    fr, falta = [], []
    for pleito in ('2022-t1', '2022-t2', '2024-t1', '2024-t2', '2026-t1'):
        for d in sorted((ROOT / 'research' / 'assinaturas' / pleito).iterdir()):
            if not d.is_dir():
                continue
            with os.scandir(d) as it:
                vazia = next(it, None) is None
            if vazia:
                continue
            f = loc / f'{pleito}_{d.name}.parquet'
            if f.exists():
                fr.append(pd.read_parquet(f, columns=None))
            else:
                falta.append(f'{pleito} {d.name}')
    for f in sorted(T2X.glob('segundo_turno_2026_*.parquet')):
        fr.append(pd.read_parquet(f).assign(pleito='2026-t2'))
    if not fr:
        return None
    d = pd.concat(fr, ignore_index=True)
    cols = ['manifest_ok', 'cadeia_ok', 'log_local', 'log_hash_ok', 'log_assinatura_ok', 'bu_local', 'bu_hash_ok', 'bu_assinatura_ok']
    for c in cols:
        d[c] = d[c].eq(True) if c in d else False
    d['com_erro'] = d['erro'].notna() if 'erro' in d else False
    g = d.groupby('pleito').agg(ufs=('uf', 'nunique'), urnas=('urna', 'size'), **{c: (c, 'sum') for c in cols}, com_erro=('com_erro', 'sum'))
    OUT_C1 = REL / 'C1'
    g.reset_index().to_csv(OUT_C1 / 'C1-08_integridade_offline_por_pleito.csv', sep=';', decimal=',', encoding='utf-8-sig', index=False)
    ruins = d[~(d.manifest_ok & d.cadeia_ok & d.bu_hash_ok & d.bu_assinatura_ok & (d.log_hash_ok | ~d.log_local) & (d.log_assinatura_ok | ~d.log_local))
              | d.com_erro]
    ruins.drop(columns=[c for c in ruins.columns if c.startswith('cert_')], errors='ignore').to_csv(
        OUT_C1 / 'C1-08_integridade_offline_excecoes.csv', sep=';', decimal=',', encoding='utf-8-sig', index=False)
    tot = {k: int(v) for k, v in g.sum().items()}
    m = {k: f'{v:,}'.replace(',', '.') for k, v in tot.items()}
    texto = (f"Manifesto assinado × log × BU conferidos só com arquivos do HD nas UFs fora da integridade por zip: {m['urnas']} urnas em "
             f"{len(g)} pleitos; manifesto ok {m['manifest_ok']}; cadeia de certificados ok {m['cadeia_ok']}; log no HD {m['log_local']}, "
             f"com hash ok {m['log_hash_ok']} e assinatura ok {m['log_assinatura_ok']}; BU com hash ok {m['bu_hash_ok']} e assinatura ok "
             f"{m['bu_assinatura_ok']}; linhas com alguma exceção {len(ruins)}. Urnas sem log no HD: {tot['urnas'] - tot['log_local']} "
             f"({'; '.join(f'{p} {u} {n}' for (p, u), n in d[~d.log_local].groupby(['pleito', 'uf']).size().items())}); nessas UFs o "
             "próprio zip oficial traz menos logs que BUs (inventário dos zips: 2022-t1 ZZ 861 logs/915 BUs, RN 7.672/7.673) e a "
             "conferência por CRC do download não acusou arquivo faltando.")
    return {'id': 'C1-08', 'status': 'parcial' if falta else 'feita', 'resultado_resumo': texto,
            'numeros_chave': json.dumps({p: {k: int(v) for k, v in r.items()} for p, r in g.to_dict('index').items()}, ensure_ascii=False),
            'arquivos': ['relatorios/verificacoes/varredura_forense/C1/C1-08_integridade_offline_por_pleito.csv',
                         'relatorios/verificacoes/varredura_forense/C1/C1-08_integridade_offline_excecoes.csv'],
            'motivo': ('em andamento; faltam: ' + ', '.join(falta[:40]) + (' …' if len(falta) > 40 else '')) if falta else
            'RDV fora desta verificação (não está no HD para essas UFs); os arquivos do HD foram conferidos contra o índice do zip publicado '
            'por CRC-32 e tamanho (scripts/verifica_baixados.py: 0 faltando, 0 divergente), não byte a byte',
            'origem': 'scripts/integridade_local.py e scripts/integridade_t2_local.py (extensão de 27/11/2026)'}


def _n(x):
    return f'{x:,}'.replace(',', '.')


def _pct(a, b):
    return f'{100 * a / b:.1f}%'.replace('.', ',')


def _pp(x, casas=2):
    return f'{x:+.{casas}f}'.replace('.', ',')


def mesarios_levantamento():
    """Confronto com o levantamento externo de 23/11/2026 (scripts/mesarios_levantamento.py), para o texto do PP-MES-01."""
    f = REL / 'POS' / 'PP-MES-02.json'
    if not f.exists():
        return ''
    j = json.loads(f.read_text(encoding='utf-8'))
    a, b, z = j['pleitos']['2026-t1'], j['pleitos']['2026-t2'], j['pleitos']['2022-t2']
    e, d2 = j['externo'], j['dois_turnos_2026']
    todos = [[c['repetidos'] for c in x['criterios'].values()] for x in (a, b, z)]      # [todos, só Brasil, só Brasil e log principal]
    local = 'seções do mesmo local'
    ef = [x for p in ('2022-t2', '2026-t1', '2026-t2') for x in j['pleitos'][p]['no_predio']]
    ps = sorted(x['p_perm'] for x in ef)
    passam = max([k + 1 for k, v in enumerate(ps) if v <= 0.05 * (k + 1) / len(ps)], default=0)
    fat = [next(x for x in j['pleitos'][p]['no_predio'] if x['desfecho'] == 'fatia_a' and 'outro local' not in x['marca'])
           for p in ('2022-t2', '2026-t1', '2026-t2')]
    enc = next(x for x in a['no_predio'] if x['desfecho'] == 'encerramento_min' and 'outro local' not in x['marca'])
    hab = [x['intermunicipais_com_habilitacao'] for x in (a, b)]
    tit = [x['intermunicipais_titular'] for x in (a, b)]
    p_fat = ' / '.join(f"{x['p_perm']:.3f}".replace('.', ',') for x in fat)
    return (f" Confronto de 30/11/2026 com o levantamento externo divulgado em 23/11/2026 (Arvor Intelligence: {_n(e['2026-t1']['repetidos'])} "
            f"números repetidos no 1º turno e {_n(e['2026-t2']['repetidos'])} no 2º; {_n(e['dois_turnos']['distintos'])} distintos): com o mesmo "
            f"recorte (só Brasil, só o log principal do pacote) a varredura conta {_n(todos[0][2])} e {_n(todos[1][2])} "
            f"({_n(d2['distintos_nos_dois_turnos_somados'])} distintos); repetidos nos dois turnos, {d2['repetidos_nos_dois_turnos']} nos dois "
            f"levantamentos; pares de seções de municípios diferentes, {a['pares_intermunicipais'] + b['pares_intermunicipais']} "
            f"({a['pares_interestaduais'] + b['pares_interestaduais']} entre UFs) nos dois. A contagem da varredura ({_n(todos[0][0])} e "
            f"{_n(todos[1][0])}) inclui o exterior ({todos[0][0] - todos[0][1]} e {todos[1][0] - todos[1][1]}) e os logs de urna substituída "
            f"({todos[0][1] - todos[0][2]} e {todos[1][1] - todos[1][2]}). Pelo local de votação, "
            f"{_pct(a['alcance'][local], todos[0][2])} e {_pct(b['alcance'][local], todos[1][2])} dos números repetidos ficam em "
            f"seções do mesmo local (2022-t2: {_pct(z['alcance'][local], todos[2][2])} de {_n(todos[2][2])}). Dos "
            f"{d2['repetidos_nos_dois_turnos']} repetidos nos dois turnos, {d2['nas_mesmas_secoes']} estão nas mesmas seções e "
            f"{d2['entre_municipios_nos_dois_turnos']} entre municípios. O mesmo número habilitou eleitores nas duas seções de municípios "
            f"diferentes em {hab[0]['nos_dois_lados']} pares do 1º turno e {hab[1]['nos_dois_lados']} do 2º. No log, toda habilitação traz a "
            "origem da digital comparada: a biometria do cadastro (só para quem é eleitor da seção) ou a colhida na própria urna no registro "
            "do mesário (leitura das mensagens do próprio log, sem documentação: em 2026-t1, as 2.951.854 habilitações feitas por número que "
            "não é eleitor da seção vêm todas com a digital colhida na urna); onde o número não é eleitor da seção, a urna não tem a "
            "biometria do titular para conferir. O número é eleitor de uma das duas "
            f"seções em {tit[0]['numero_e_eleitor_de_uma_das_duas_secoes']} e {tit[1]['numero_e_eleitor_de_uma_das_duas_secoes']} pares e de "
            f"nenhuma em {tit[0]['de_nenhuma']} e {tit[1]['de_nenhuma']}. Em {tit[0]['pelo_cadastro_num_lado_e_habilitacao_no_outro']} par "
            "(Itanhaém × Peruíbe, 1º turno) as habilitações se intercalam a 160 s: em Peruíbe a digital bateu com a biometria do cadastro do "
            "titular; em Itanhaém, com a colhida na urna — duas pessoas sob o mesmo número, uma delas o titular. Seções com número repetido × "
            f"outras seções do mesmo prédio (permutação da marca dentro do prédio; {len(ps)} testes): fatia de A "
            f"{' / '.join(_pp(x['diferenca']) for x in fat)} p.p. em 2022-t2, 2026-t1 e 2026-t2 (valor-p {p_fat}); {passam} de {len(ps)} "
            f"passa BH 5%: o encerramento de 2026-t1 ({_pp(enc['diferenca'])} min). Arquivos: POS/PP-MES-02_varredura_x_levantamento.csv, "
            "PP-MES-02_pares_entre_municipios.csv e PP-MES-02_secoes_com_repetido_x_predio.csv.")


def mesarios():
    r = {p: json.loads((MES / f'resumo_{p}.json').read_text(encoding='utf-8')) for p in ('2022-t2', '2026-t1', '2026-t2')}

    def fora(x):
        return x['por_alcance']['mesma UF, outro município'] + x['por_alcance']['UFs diferentes']
    return {'id_sugerido': 'PP-MES-01', 'titulo': 'Mesmo número de título de mesário registrado em seções de municípios diferentes no mesmo dia',
            'pleito': '2022-t2, 2026-t1, 2026-t2', 'cargo': 'não se aplica', 'uf': 'BR',
            'escopo': ' / '.join(f"{p}: {fora(x)} títulos entre {x['titulos_distintos']:,} ".replace(',', '.') for p, x in r.items()),
            'tipo': 'identidade repetida entre seções (verificação criada depois do protocolo v1.0)',
            'efeito': 'Títulos em municípios diferentes: 23 (2022-t2), 23 (2026-t1) e 20 (2026-t2); nenhum se repete nos dois turnos de 2026. '
                      'Menor intervalo entre os dois registros: 1 s, 3 s e 21 s; até 60 s em 5, 4 e 3 casos (12 no total, contra 7,8 esperados em '
                      'pares ao acaso com o mesmo padrão de registros; a diferença não é significativa). Em 2026, '
                      'em 18 de 23 e 14 de 20 casos o título tem dois registros numa seção (abertura e encerramento) e um só na outra. Nas seções '
                      'em que ele aparece uma só vez (20 e 22), há outro mesário com registro único em fase diferente em 15 e 13 (referência 23%) e '
                      'um título a até 4 dígitos de distância no mesmo log em 9 e 9 (referência 5% a 6%). Dígito verificador válido em todos os '
                      'registros.' + mesarios_levantamento(),
            'efeito_num': 23, 'materialidade_min': 0, 'materialidade_max': 0,
            'margem_referencia': 'não se aplica (registro de presença de mesário; nenhum voto depende dele)',
            'artefato_excluido': 'só o dia do pleito; o título nunca é guardado (identificador com chave local); hora convertida para Brasília',
            'controles': '2022-t2 com a mesma regra (mesma quantidade); pares de seções ao acaso com a mesma régua de intervalo; títulos repetidos '
                         'dentro do mesmo município e zona (5.123 / 7.140 / 4.802) como referência de mesário que atende mais de uma seção',
            'hipoteses': ['número digitado com diferença de poucos dígitos na abertura ou no encerramento, que coincide com o título de mesário de outra cidade',
                          'mesário que mudou de seção ao longo do dia (4 casos de 2026-t2 com 9 h de intervalo, 3 na mesma zona de MG)',
                          'a explicação divulgada pelo TSE em 23/11/2026 sobre "mesários virtuais" (não confrontada aqui com dado oficial)'],
            'status_sugerido': 'PLAUSIVEL-EXPLICAVEL',
            'dados_externos': 'lista de convocação de mesários por seção (TRE) para os 43 casos de 2026; regra de validação do título no registro do mesário',
            'fonte': ['research/varredura_forense/mesarios/resumo_2022-t2.json', 'research/varredura_forense/mesarios/resumo_2026-t1.json',
                      'research/varredura_forense/mesarios/resumo_2026-t2.json', 'build/mes_digitacao_2026.log', 'build/mes_casos_2026-t1.log',
                      'relatorios/verificacoes/varredura_forense/POS/PP-MES-02.json', 'scripts/mesarios_levantamento.py'],
            'prioridade': 2}


def rs_191():
    """Achado novo de 29/11/2026: única seção de 2026-t2 com log ≠ BU que não tinha dossiê (apontada no fechamento do C2-01-D)."""
    return {'id_sugerido': 'C2-01-F', 'titulo': 'RS 89060/17/191 (2026 T2): BU com 92 comparecimentos e 90 votos computados nos dois logs da seção',
            'pleito': '2026-t2', 'cargo': 'PRESIDENTE', 'uf': 'RS', 'escopo': '1 seção; 98 aptos, 92 comparecimentos (13: 34; 22: 55; branco 2; nulo 1)',
            'tipo': 'log × BU (contagem de votos)',
            'efeito': 'A urna original (série 02320374) tem 15 votos computados entre 08:08 e 09:02; às 09:02:34 o log para no meio de uma '
                      'identificação de eleitor e só volta às 09:38:59, com a urna religada; depois disso há mais uma habilitação e um "Voto '
                      'confirmado" sem a linha "computado", e o log termina às 09:42:39. A urna de contingência (série 02317450) entra às '
                      '09:58:06 e computa 75 votos entre 10:03 e 16:10. São 16 habilitações e 16 votos confirmados na original e 75 na substituta: '
                      '91, contra 92 no BU. Um dos 2 votos de diferença segue o padrão do C2-01-D (voto confirmado, reinício, sem a linha '
                      '"computado"); o outro não tem linha nenhuma nos dois logs. O log da original não tem linha alguma por 36 minutos.',
            'efeito_num': 2, 'materialidade_min': 1, 'materialidade_max': 2,
            'margem_referencia': 'margem da seção 21 votos (55 × 34); margem do RS no 2º turno de 2026 muito superior a 2 votos',
            'artefato_excluido': 'os dois logd.dat do pacote lidos por inteiro com o leitor do projeto; contagem só do dia 25/10/2026; BU com hash e '
                                 'assinatura conferidos contra o manifesto',
            'controles': 'das 26.384 seções com 2 ou mais ligamentos no dia, 26.377 fecham com o BU (fechamento do C2-01-D)',
            'hipoteses': ['voto registrado pela urna original durante o período em que o log não gravou linhas (o BU lista 2 cargas)',
                          'voto confirmado antes de um desligamento e não registrado como "computado" (padrão do C2-01-D), duas vezes',
                          'diferença na forma de o BU somar as duas cargas'],
            'status_sugerido': 'PLAUSIVEL-EXPLICAVEL',
            'dados_externos': 'ata da seção e registro de ocorrências da mesa (TRE-RS); RDV da seção',
            'fonte': ['research/varredura_forense/logs/logs_2026-t2.parquet', 'research/varredura_forense/bu/secoes_2026-t2.parquet',
                      'research/segundo_turno_2026/logs/RS/o03221rs8906000170191-log.jez', 'research/varredura_forense/fechamentos/C2-01-D.json'],
            'prioridade': 2}


def c6_novos():
    """Achados das checagens C6 escritas em 29/11/2026 (scripts/varredura_forense_c6b.py)."""
    f = 'relatorios/verificacoes/varredura_forense/C6/'
    com = {'cargo': 'PRESIDENTE', 'uf': 'BR', 'materialidade_min': 0, 'materialidade_max': 0, 'prioridade': 3}
    return [
        {**com, 'id_sugerido': 'C6-07-A', 'pleito': '2022-t2 / 2026-t2',
         'titulo': 'Ordem da carga da urna na zona associada à variação do voto entre os turnos dentro do prédio, com sinal oposto em 2022 e 2026',
         'escopo': '471.979 e 499.174 seções com data de carga no BU', 'tipo': 'atributo técnico (calendário da carga) × resultado',
         'efeito': 'Da primeira à última urna carregada na zona, dentro do prédio: −0,24 p.p. na variação da fatia de A em 2022 (t −16,7) e +0,28 em '
                   '2026 (t 18,3). O placebo dá o mesmo tamanho: a ordem de carga de 2022 contra a variação do voto de 2026 nas mesmas seções, +0,23 '
                   '(t 15,7); a de 2026 contra a de 2022, −0,26 (t −16,7). O gradiente do número da seção no prédio tem os mesmos sinais (−0,40 em '
                   '2022; +0,35 em 2026). Dias entre a carga e o pleito: 0,00 ± 0,01 e −0,04 ± 0,02 p.p. por 10 dias.',
         'efeito_num': 0.28, 'margem_referencia': 'não se aplica: o placebo reproduz o efeito',
         'artefato_excluido': 'efeito fixo de prédio; erro-padrão agrupado por prédio; data de carga lida do BU assinado; seções com carga a mais de 90 dias fora',
         'controles': 'placebo cruzado entre 2022 e 2026; mesma regressão com o número da seção (C6-06); carga no dia como grupo à parte (28 e 5 seções)',
         'hipoteses': ['a carga segue a ordem das seções, e a ordem das seções acompanha a idade do eleitorado', 'efeito do momento da carga sobre o voto'],
         'status_sugerido': 'EXPLICADO', 'dados_externos': 'nenhum', 'fonte': [f + 'C6-07_calendario_da_carga.csv', f + 'C6-06_numero_da_secao.csv']},
        {**com, 'id_sugerido': 'C6-09-A', 'pleito': '2022-t2 / 2026-t2',
         'titulo': 'Estrutura de correlações entre resultado e processo difere entre 2022 e 2026 além do ruído de amostragem',
         'escopo': '470.892 e 497.879 seções', 'tipo': 'estabilidade da estrutura de dependência entre pleitos',
         'efeito': 'Distância de Frobenius entre as matrizes de correlação de postos dos dois pleitos: 0,153 dentro do prédio e 0,425 bruta, contra '
                   '0,025 e 0,028 entre duas metades de prédios do mesmo pleito. As mudanças dentro do prédio são pequenas: fatia de A × variação do '
                   'comparecimento de 0,02 para 0,08; variação do voto × habilitação manual de 0,04 para −0,02; fatia de A × habilitação manual de '
                   '0,02 para 0,06. Nenhuma correlação entre voto e troca de urna, voto tardio, encerramento ou cancelamento passa de 0,011 em '
                   'módulo, dentro do prédio, em nenhum dos dois pleitos. A régua "entre metades" mede só ruído de amostragem: a distância entre '
                   '2018 e 2022 é 0,264 e a entre o 1º e o 2º turno do mesmo ano passa de 1,1.',
         'efeito_num': 0.153, 'margem_referencia': 'não se aplica (correlações de até 0,08 em módulo)',
         'artefato_excluido': 'correlação de postos; centragem no prédio; referência por divisão dos prédios em metades (10 sorteios)',
         'controles': 'matriz bruta e dentro do prédio; distância entre metades do mesmo pleito',
         'hipoteses': ['o sentido da variação do voto por idade do eleitorado muda de um pleito para o outro (C6-06), e a habilitação manual acompanha a idade',
                       'mudança de comportamento do processo em 2026'],
         'status_sugerido': 'PLAUSIVEL-EXPLICAVEL', 'dados_externos': 'perfil do eleitorado por seção de 2026 (idade)',
         'fonte': [f + 'C6-09_correlacoes_2022_x_2026.csv', f + 'C6-09_distancia_entre_matrizes.csv']},
        {**com, 'id_sugerido': 'C6-11-A', 'pleito': '2014-t2 / 2018-t2 / 2022-t2', 'cargo': 'PRESIDENTE e GOVERNADOR', 'uf': 'BA, CE, MG, PA, PE, RJ, RS, SC, SP',
         'titulo': 'Seções com resíduo extremo para presidente e para governador ao mesmo tempo: 81, contra 15 esperadas sob independência '
                   'e 44 a 53 com referência que respeita a dependência entre os cargos',
         'escopo': '15 combinações de UF e pleito com 2º turno de governador; 477.468 seções', 'tipo': 'mesma urna, dois cargos',
         'efeito': 'Seções além de 3 desvios-padrão no resíduo dos dois cargos: 9 em 2014, 44 em 2018 e 28 em 2022 (81), contra 1,4, 9,9 e 3,7 '
                   'esperadas se os dois resíduos fossem independentes. Os resíduos não são independentes (correlação de −0,44 a +0,15) e têm '
                   'caudas pesadas; por permutação ou cópula com as caudas observadas esperam-se 44 a 53. As maiores contagens: RJ 2018 (22), SP '
                   '2022 (22), MG 2018 (14). Nas 28 de '
                   '2022 nenhuma teve troca de urna no dia (1,1% nas demais seções) e 3,6% têm algum log de contingência no pacote (4,4%). O '
                   'eleitorado mudou entre os turnos em 17,9% delas (11,2% nas demais). Não há teste para 2026.',
         'efeito_num': 81, 'materialidade_max': 24000,
         'margem_referencia': 'cerca de 24 mil comparecimentos nas 81 seções (mediana perto de 300 por seção), somados três pleitos',
         'artefato_excluido': 'resíduo de cada cargo calculado contra as outras seções do mesmo prédio; finalistas de governador = os dois mais votados do '
                              '2º turno; BWEB deduplicado',
         'controles': 'contagem esperada sob independência; taxa de troca de urna e de contingência nas seções extremas',
         'hipoteses': ['composição do eleitorado da seção diferente da do prédio (em 2018, 68% são a seção de número mais alto), com voto casado nos dois cargos',
                       'mudança de quem compareceu entre os turnos na seção', 'algo próprio da urna ou da seção naquele dia'],
         'status_sugerido': 'PLAUSIVEL-EXPLICAVEL', 'dados_externos': 'BWEB de governador do 2º turno de 2026; caderno de votação',
         'fonte': [f + 'C6-11_presidente_x_governador.csv']}]


def monta():
    OUT.mkdir(parents=True, exist_ok=True)
    pos = _ch(json.loads((REL / 'POS' / 'POS_resumo.json').read_text(encoding='utf-8')))
    t2x = t2_demais_ufs()
    saida = {}
    for cam in ('C1', 'C2', 'C3', 'C4', 'C6', 'C7', 'C8'):
        cur = _ch(json.loads((REL / cam / f'{cam}_resumo.json').read_text(encoding='utf-8')))
        fa = next(ANT.glob(f'varredura_{cam}__*.json'), None)
        ant = json.loads(fa.read_text(encoding='utf-8')) if fa else {'checagens': [], 'achados': []}
        ant_ch = {x['id']: x for x in ant['checagens']}
        ids = list(dict.fromkeys(list(ant_ch) + list(cur) + [i for i in pos if i.startswith(cam)]))
        checagens = []
        for i in sorted(ids):
            c, a = cur.get(i), ant_ch.get(i, {})
            if i in pos and (c is None or c.get('status') != 'feita'):
                c, texto, origem = pos[i], TEXTO_POS.get(i, ''), 'passadas (varredura_forense_pos.py)'
            elif c is None:
                c, texto, origem = {'status': a.get('status', 'nao_feita'), 'motivo': a.get('motivo', ''), 'numeros_chave': {}, 'arquivos': []}, '', 'rodada de 05/11 (sem resultado novo)'
            else:
                mesmo = a.get('status') == c.get('status')
                texto = TEXTO_NOVO.get(i) or (a.get('resultado_resumo', '') if mesmo else '')
                origem = 'script da camada (rodada de 11/2026)'
                if i in MAIS and (extra := MAIS[i](c.get('numeros_chave'))):
                    texto = (texto + ' ' + extra).strip()
            motivo = MOTIVO_NOVO.get(i) or str(c.get('motivo') or '')
            if motivo.startswith('erro: KeyError'):
                motivo = 'sem código: a checagem estava em construção quando o disco antigo se perdeu (lacuna)'
            checagens.append({'id': i, 'status': c.get('status', ''), 'resultado_resumo': texto,
                              'numeros_chave': json.dumps(c['numeros_chave'], ensure_ascii=False, default=str)[:6000] if c.get('numeros_chave') else '',
                              'arquivos': [_rel(x) for x in (c.get('arquivos') or [])], 'motivo': motivo, 'origem': origem})
        fach = REL / cam / f'{cam}_achados.json'
        if fach.exists() and (ach := json.loads(fach.read_text(encoding='utf-8'))):
            achados = ach if isinstance(ach, list) else ach.get('achados', [])
        else:
            achados = [dict(a) for a in ant.get('achados', [])]
        for a in achados:
            for k, v in PATCH.get(a.get('id_sugerido'), {}).items():
                if k == 'efeito+':
                    a['efeito'] = f"{RODADA}{v} | Texto anterior: {a.get('efeito', '')}"
                else:
                    a[k] = v
        for a in achados:
            a['fonte'] = [_rel(x) for x in (a.get('fonte') or [])]
        saida[cam] = {'camada': cam, 'checagens': checagens, 'achados': achados}
    c108 = c1_08()
    if c108:
        saida['C1']['checagens'] = [c108 if c['id'] == 'C1-08' else c for c in saida['C1']['checagens']]
    # C1-A12: integridade de 2026-t2 — a conferência "como antes" cobre as 14 UFs do sistema de resultados; a extensão cobre as demais
    for a in saida['C1']['achados']:
        if a.get('id_sugerido') == 'C1-A12':
            a['titulo'] = 'Integridade de 2026-t2: 14 UFs na conferência original; as demais conferidas só com arquivos do HD'
            txt = ('a conferência de outubro, refeita, cobre 401.869 urnas das 14 UFs do sistema de resultados (log e BU com hash e assinatura ok, '
                   'cadeia de certificados ok em todas).')
            if t2x:
                txt += (f" Extensão desta rodada às outras {t2x['ufs']} UFs (incluído o exterior), só com manifesto, log e BU do HD: {t2x['urnas']} "
                        f"urnas; manifesto ok {t2x['manifesto_ok']}; cadeia ok {t2x['cadeia_ok']}; log com hash ok {t2x['log_hash_ok']} e assinatura ok "
                        f"{t2x['log_assinatura_ok']}; BU com hash ok {t2x['bu_hash_ok']} e assinatura ok {t2x['bu_assinatura_ok']}; com erro {t2x['com_erro']}.")
                completo = t2x['urnas'] and min(t2x[k] for k in ('manifesto_ok', 'cadeia_ok', 'bu_hash_ok', 'bu_assinatura_ok')) == t2x['urnas']
                a['status_sugerido'] = 'EXPLICADO' if completo and t2x['com_erro'] == 0 else 'NAO_TESTAVEL'
            a['efeito'] = f"{RODADA}{txt} | Texto anterior: {a.get('efeito', '')}"
    saida['C7']['achados'].append(mesarios())
    saida['C2']['achados'].append(rs_191())
    saida['C6']['achados'].extend(c6_novos())
    f5 = ROOT / 'research' / 'varredura_forense' / 'sintese' / 'c5_resultado.json'
    if f5.exists():
        c5 = json.loads(f5.read_text(encoding='utf-8'))
        est = pd.read_csv(REL / 'C5' / 'C5-01_fora4_por_estrato.csv', sep=';', decimal=',', encoding='utf-8-sig')
        est = est[est.estrato_tipo == 'agregacao']
        pg = pd.read_csv(REL / 'C5' / 'C5-10_pres_gov_por_uf.csv', sep=';', decimal=',', encoding='utf-8-sig')
        for c in c5['checagens']:
            # correções de 27/11 sobre a síntese (ver build/referencias_anteriores.txt): C5-01 e C5-09 refeitas com o inventário de
            # agregadas de 2026; C5-10 refeita com o percentual em float
            if c['id'] == 'C5-01':
                c['status'], c['motivo'] = 'feita', ('estrato de seções agregadas disponível para 2018, 2022 e 2026; o BWEB de 2014 não tem o campo')
                c['numeros_chave']['secoes por estrato de agregacao (universo original)'] = {
                    f'{int(r.ano)} | {r.estrato}': int(r.secoes) for r in est.itertuples()}
                c['numeros_chave']['fora4_terc_livre_por_10mil por estrato de agregacao'] = {
                    f'{int(r.ano)} | {r.estrato}': round(float(r.fora4_terc_livre_por_10mil), 2) for r in est.itertuples()}
            if c['id'] == 'C5-09':
                c['resultado_resumo'] = c['resultado_resumo'].split(' O número de seções agregadas (n_agreg_t1')[0]
                c['numeros_chave'].pop('linhas com n_agreg_t1 vazio', None)
            if c['id'] == 'C5-10':
                assert pg.comparecimento_geral_pct.min() > 0, 'C5-10 ainda com percentual negativo: refazer antes de montar'
                c['motivo'] = c['motivo'].split(' A coluna comparecimento_geral_pct está negativa')[0]
            c['numeros_chave'] = json.dumps(c.get('numeros_chave', {}), ensure_ascii=False, default=str)[:6000]
            c['origem'] = 'síntese dos CSVs da C5 (scripts c5a/c5b, 13/11/2026)'
        e26 = {r.estrato: r for r in est[est.ano == 2026].itertuples()}
        for a in c5.get('achados', []):
            if a.get('id_sugerido') == 'C5-01-A':
                a['artefato_excluido'] = a['artefato_excluido'].replace(
                    'Agregação de seções só pôde ser separada em 2018 e 2022.',
                    'Agregação de seções separada em 2018, 2022 e 2026 (em 2026: ' + '; '.join(
                        f'{k}: {int(r.secoes)} seções, {r.fora4_terc_livre_por_10mil:.2f} por 10 mil'.replace('.', ',') for k, r in e26.items())
                    + '); 2014 não tem o campo.')
                a['dados_externos'] = 'lista por seção com votos (está só no parquet de research/varredura_forense/C5)'
            if a.get('id_sugerido') == 'C5-09-B':
                a['artefato_excluido'] = a['artefato_excluido'].replace(
                    'Agregação de 2026 não testada (n_agreg vazio).', 'Agregação de 2026: nenhuma das 4 seções tem seção agregada nos dois turnos.')
                a['dados_externos'] = 'log das 4 seções'
        saida['C5'] = {'camada': 'C5', 'checagens': c5['checagens'], 'achados': c5.get('achados', [])}
    for cam, d in saida.items():
        (OUT / f'{cam}.json').write_text(json.dumps(d, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
        st = pd.Series([c['status'] for c in d['checagens']]).value_counts().to_dict()
        print(cam, 'checagens', len(d['checagens']), st, '| achados', len(d['achados']), flush=True)
    return saida


if __name__ == '__main__':
    monta()
