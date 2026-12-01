#!/bin/sh
# Verificações que dependiam de integridade, cadência e RDV (prontos em 24–25/11): pendentes de C4, C6, C7, C8 e as camadas
# leves C1, C3 e C2. Em série (um leitor a mais no HD, quase tudo parquet). Log: build/cadeia_camadas.log; saída em build/cam_<id>.log.
# C2 fica por último: uma checagem usa cadeia_ok (cadeia de certificados), que só existe depois de build/cadeia_ac_local.py aplica.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
PY=.venv-report/Scripts/python.exe
L=build/cadeia_camadas.log
etapa() {
  n=$1; shift
  grep -q "^   ok $n " $L 2>/dev/null && { echo "   (já ok) $n" >> $L; return 0; }
  echo "== $n $(date '+%d/%m %H:%M')" >> $L
  $PY "$@" >> build/cam_$n.log 2>&1 && { echo "   ok $n $(date '+%d/%m %H:%M')" >> $L; return 0; }
  echo "   FALHOU $n rc=$? $(date '+%d/%m %H:%M')" >> $L; return 1
}
echo "== início dependentes $(date '+%d/%m %H:%M')" >> $L
for i in C4-03 C4-10 C4-15; do etapa $i scripts/varredura_forense_c4.py $i; done
for i in C6-01 C6-05; do etapa $i scripts/varredura_forense_c6.py $i; done
for i in C7-07 C7-08; do etapa $i scripts/varredura_forense_c7.py $i; done
for i in C8-09 C8-09a C8-02 C8-08 C8-11; do etapa $i scripts/varredura_forense_c8.py $i; done
etapa C3 scripts/varredura_forense_c3.py
etapa C1 scripts/varredura_forense_c1.py
until [ -s build/cadeia_ac_aplica.log ] && grep -q "falhas" build/int_relatorio_cadeia.log 2>/dev/null; do sleep 300; done
etapa C2 scripts/varredura_forense_c2.py
echo "== fim dependentes $(date '+%d/%m %H:%M')" >> $L
