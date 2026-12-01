#!/bin/sh
# Camadas da varredura forense que não dependem da integridade nem da passada de logs: C5a, C5b.
# Log: build/cadeia_camadas.log; etapas em build/cam_<nome>.log.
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
echo "== início $(date '+%d/%m %H:%M')" >> $L
etapa C5a scripts/varredura_forense_c5a.py
etapa C5b scripts/varredura_forense_c5b.py
echo "== fim $(date '+%d/%m %H:%M')" >> $L
