#!/bin/sh
# Passada única de logs da varredura forense (C3/C2/C6/C7/C8) + consolida, nos 6 pleitos. Espera a cadeia_local_3 terminar
# (evita duas leituras pesadas no HD). Log: build/cadeia_logs.log; etapas em build/vlogs_<nome>.log. Retomável (cache por bloco).
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
PY=.venv-report/Scripts/python.exe
L=build/cadeia_logs.log
until grep -q "^== fim" build/cadeia_local_3.log 2>/dev/null; do sleep 120; done
etapa() {
  n=$1; shift
  grep -q "^   ok $n " $L 2>/dev/null && { echo "   (já ok) $n" >> $L; return 0; }
  for i in 1 2 3; do
    echo "== $n tentativa $i $(date '+%d/%m %H:%M')" >> $L
    $PY "$@" >> build/vlogs_$n.log 2>&1 && { echo "   ok $n $(date '+%d/%m %H:%M')" >> $L; return 0; }
    echo "   rc=$? $n" >> $L; sleep 60
  done
  echo "   FALHOU $n" >> $L; return 1
}
echo "== início $(date '+%d/%m %H:%M')" >> $L
for p in 2026-t2 2022-t2 2026-t1 2022-t1 2024-t1 2024-t2; do
  etapa passada_$p scripts/varredura_forense_logs.py passada $p --procs 6 && etapa consolida_$p scripts/varredura_forense_logs.py consolida $p
done
echo "== fim $(date '+%d/%m %H:%M')" >> $L
