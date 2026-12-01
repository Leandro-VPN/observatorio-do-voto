#!/bin/sh
# Checagens de C4, C6, C7 e C8 que não dependem da integridade, da passada de logs, da cadência nem do RDV.
# Cada ID num processo (C4/C6/C7/C8 param no primeiro erro). Log: build/cadeia_camadas.log; saída em build/cam_<id>.log.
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
echo "== início parte 2 $(date '+%d/%m %H:%M')" >> $L
for i in C4-01 C4-02 C4-04 C4-05 C4-07 C4-08 C4-11 C4-12 C4-13 C4-14; do etapa $i scripts/varredura_forense_c4.py $i; done
for i in C6-02 C6-03 C6-06 C6-07 C6-08 C6-09 C6-10 C6-11 C6-12 C6-13; do etapa $i scripts/varredura_forense_c6.py $i; done
for i in C7-01 C7-01s C7-02 C7-03 C7-04 C7-05 C7-06 C7-09 C7-11 C7-13; do etapa $i scripts/varredura_forense_c7.py $i; done
for i in C8-01 C8-03 C8-03c C8-04 C8-04p C8-09a C8-10 C8-12; do etapa $i scripts/varredura_forense_c8.py $i; done
echo "== fim parte 2 $(date '+%d/%m %H:%M')" >> $L
