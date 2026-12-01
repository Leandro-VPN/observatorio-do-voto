#!/bin/sh
# BWEB presidente por UF (uf_pipeline.prepare: HTTP Range, recibo bu.json). Só rede; não lê logs.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
for uf in SP MG PR PE PA RJ RS CE SC MA; do
  for e in 2022-1 2022-2 2026-1; do
    y=${e%-*}; t=${e#*-}
    for i in 1 2 3; do
      .venv-report/Scripts/python.exe -c "
import uf_pipeline as U, json
f=U.folder_for('$uf',$y,$t); U.prepare('$uf',$y,$t,f)
print('$uf', '$e', json.load(open(f/'bu.json',encoding='utf-8'))['rows'], flush=True)" && break
      echo "falhou $uf $e tentativa $i"; sleep 60
    done
  done
done
echo "== fim $(date '+%d/%m %H:%M')"
