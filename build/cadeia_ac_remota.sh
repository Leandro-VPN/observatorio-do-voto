#!/bin/sh
# Leitura remota dos certificados que faltam (build/cadeia_ac_remota.py) e, se a fila local já tiver tentado aplicar sem ela,
# aplica a cadeia e refaz o relatório de integridade. Log: build/cadeia_ac_remota.log
cd /e/voto || exit 1
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
PY=.venv-report/Scripts/python.exe
echo "== início $(date '+%d/%m %H:%M')" >> build/cadeia_ac_remota.log
$PY build/cadeia_ac_remota.py --threads 8 >> build/cadeia_ac_remota.log 2>&1 || { echo "FALHOU remota rc=$? $(date '+%d/%m %H:%M')" >> build/cadeia_ac_remota.log; exit 1; }
echo "   ok remota $(date '+%d/%m %H:%M')" >> build/cadeia_ac_remota.log
# espera a fila local (coleta -> aplica) chegar à aplicação
until [ -s build/cadeia_ac_aplica.log ]; do sleep 120; done
sleep 30
if grep -q "falta a leitura remota" build/cadeia_ac_aplica.log; then
  $PY build/cadeia_ac_local.py aplica > build/cadeia_ac_aplica.log 2>&1 && $PY scripts/make_integridade_report.py > build/int_relatorio_cadeia.log 2>&1
  echo "   aplica+relatório rc=$? $(date '+%d/%m %H:%M')" >> build/cadeia_ac_remota.log
fi
tail -n 3 build/cadeia_ac_remota.log; cat build/cadeia_ac_aplica.log; tail -n 3 build/int_relatorio_cadeia.log
