#!/bin/sh
# Parte 3: tabelas técnicas de C6 (BWEB local, sem integridade) e as C6-02..12 que dependem delas.
# A calibração de C6-01 (certificado do 2026-t2) fica para depois da integridade. Log: build/cadeia_camadas.log.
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
echo "== início parte 3 $(date '+%d/%m %H:%M')" >> $L
for p in 2014-t1 2014-t2 2018-t1 2018-t2 2022-t1 2022-t2 2026-t1; do etapa tecnico_$p scripts/varredura_forense_c6.py --tecnico $p; done
for i in C6-02 C6-03 C6-06 C6-07 C6-08 C6-09 C6-10 C6-11 C6-12; do etapa $i scripts/varredura_forense_c6.py $i; done
echo "== fim parte 3 $(date '+%d/%m %H:%M')" >> $L
