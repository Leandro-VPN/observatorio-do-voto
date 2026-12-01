#!/bin/sh
# 30/11/2026: relê os pacotes com mais de um log (regra de papel 2) e os que ficaram fora da lista; depois consolida.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
for pl in 2026-t2 2026-t1 2022-t2 2022-t1 2024-t1 2024-t2; do
  for fase in repasse consolida; do
    if grep -q "   ok ${fase}_${pl} " build/cadeia_repasse.log 2>/dev/null; then continue; fi
    echo "== ${fase} ${pl} $(date '+%d/%m %H:%M')" >> build/cadeia_repasse.log
    .venv-report/Scripts/python.exe scripts/varredura_forense_logs.py $fase $pl --procs 4 > build/repasse_${fase}_${pl}.log 2>&1
    rc=$?
    if [ $rc -ne 0 ]; then echo "   ERRO ${fase}_${pl} rc=$rc" >> build/cadeia_repasse.log; exit 1; fi
    echo "   ok ${fase}_${pl} $(date '+%d/%m %H:%M')" >> build/cadeia_repasse.log
  done
done
echo "== fim $(date '+%d/%m %H:%M')" >> build/cadeia_repasse.log
