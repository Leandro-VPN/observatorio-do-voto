#!/bin/sh
# Espera a conferência de CRC terminar e roda, em sequência, as seções 1º x 2º turno 2026 e a habilitação 2026.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
until grep -q "^== fim" build/verifica_baixados_todos.log; do sleep 60; done
echo "== virada coleta $(date '+%d/%m %H:%M')"
.venv-report/Scripts/python.exe scripts/virada_1t_2t_2026.py coleta; echo "rc=$?"
echo "== padroes coleta_2026 $(date '+%d/%m %H:%M')"
.venv-report/Scripts/python.exe scripts/padroes_2t.py coleta_2026; echo "rc=$?"
echo "== fim $(date '+%d/%m %H:%M')"
