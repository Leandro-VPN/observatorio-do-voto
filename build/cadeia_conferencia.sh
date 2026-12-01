#!/bin/sh
# Recibos locais dos logs das 11 UFs (conferem CRC-32/tamanho e gravam recibo) e depois a conferência geral, que aceita
# esses recibos sem reler o arquivo. Ao fim grava '== fim' em verifica_baixados_todos.log (gatilho da cadeia_local_1).
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
for i in 1 2 3 4 5; do
  echo "== recibos tentativa $i $(date '+%d/%m %H:%M')" >> build/recibos_logs_locais.log
  .venv-report/Scripts/python.exe scripts/recibos_logs_locais.py --threads 6 >> build/recibos_logs_locais.log 2>&1 && break
  sleep 60
done
for i in 1 2 3 4 5; do
  echo "== conferencia tentativa $i $(date '+%d/%m %H:%M')" >> build/verifica_baixados_todos.log
  .venv-report/Scripts/python.exe scripts/verifica_baixados.py >> build/verifica_baixados_todos.log 2>&1 && break
  sleep 60
done
echo "== fim $(date '+%d/%m %H:%M')" >> build/verifica_baixados_todos.log
