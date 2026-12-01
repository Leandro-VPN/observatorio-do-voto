#!/bin/sh
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
L=build/cadeia_dependentes_logs.log
echo "== pos $(date '+%H:%M')" >> $L
.venv-report/Scripts/python.exe scripts/varredura_forense_pos.py > build/dep_pos.log 2>&1; echo "   rc pos $? $(date '+%H:%M')" >> $L
echo "== c6b $(date '+%H:%M')" >> $L
.venv-report/Scripts/python.exe scripts/varredura_forense_c6b.py > build/dep_c6b.log 2>&1; echo "   rc c6b $? $(date '+%H:%M')" >> $L
echo "== boca $(date '+%H:%M')" >> $L
.venv-report/Scripts/python.exe scripts/boca_de_urna_x_encerramento.py > build/dep_boca.log 2>&1; echo "   rc boca $? $(date '+%H:%M')" >> $L
echo "== fim $(date '+%H:%M')" >> $L
