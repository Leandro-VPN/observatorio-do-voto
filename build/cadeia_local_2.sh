#!/bin/sh
# Retomada após a queda de energia de 11/11: termina a conferência de CRC (retoma pelo cache) e, em seguida, o último voto
# do 2º turno de 2026 (lê os logs do HD; retoma pelo cache de blocos de 500 logs).
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
sh build/cadeia_conferencia.sh
for i in 1 2 3; do
  echo "== ultimo_voto tentativa $i $(date '+%d/%m %H:%M')" >> build/ultimo_voto_2026t2.log
  .venv-report/Scripts/python.exe scripts/ultimo_voto_2026t2.py >> build/ultimo_voto_2026t2.log 2>&1 && break
  sleep 60
done
echo "== fim $(date '+%d/%m %H:%M')" >> build/ultimo_voto_2026t2.log
