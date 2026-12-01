#!/usr/bin/env bash
# Coletores pequenos (fila em série). Log: build/coleta_pequenos.log
cd /e/voto || exit 1
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
P=.venv-report/Scripts/python.exe
L=build/coleta_pequenos.log
passo() { echo "== $1 $(date '+%d/%m %H:%M')" >> $L; shift; "$@" >> $L 2>&1; echo "rc=$?" >> $L; }
echo "== inicio $(date '+%d/%m %H:%M')" > $L
TODAS=AC,AL,AM,AP,BA,CE,DF,ES,GO,MA,MG,MS,MT,PA,PB,PE,PI,PR,RJ,RN,RO,RR,RS,SC,SE,SP,TO,ZZ
passo "bweb presidente 2014/2018/2022 país" $P scripts/bu_capture_all.py --years 2014,2018,2022 --offices PRESIDENTE --ufs $TODAS
passo "bweb padrão 11 UFs (governador, prefeito, presidente 2014/2018)" $P scripts/bu_capture_all.py --years 2012,2014,2016,2018,2020,2022,2024,2026
passo "ceft 11 UFs" $P scripts/ceft_capture.py
passo "perfil 2022" $P scripts/profile_capture.py 2022
passo "resultados 2026 por município (27 UFs)" $P scripts/t2_2026_collect.py mun AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO
mkdir -p research/eleitorado/perfil_comparecimento research/ibge
for ano in 2018 2022 2026; do
  passo "perfil comparecimento $ano" curl -sS -f -o research/eleitorado/perfil_comparecimento/perfil_comparecimento_abstencao_$ano.zip \
    https://cdn.tse.jus.br/estatistica/sead/odsele/perfil_comparecimento_abstencao/perfil_comparecimento_abstencao_$ano.zip
done
passo "ibge municipios" curl -sS -f -o research/ibge/municipios_aninhado.json "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"
passo "ibge municipios nivelado" curl -sS -f -o research/ibge/municipios_nivelado.json "https://servicodados.ibge.gov.br/api/v1/localidades/municipios?view=nivelado" && cp research/ibge/municipios_nivelado.json research/ibge/municipios.json
passo "ibge sidra 9514 idades" curl -sS -f -o research/ibge/sidra_9514_idades.json "https://apisidra.ibge.gov.br/values/t/9514/n6/all/v/93/p/2022/c2/6794/c287/100362,93070,93084,93085,6572,6573,6574/c286/113635"
passo "ibge sidra 6579 estimativas" curl -sS -f -o research/ibge/sidra_6579_estimativas.json "https://apisidra.ibge.gov.br/values/t/6579/n6/all/v/9324/p/last%202"
echo "== fim $(date '+%d/%m %H:%M')" >> $L
