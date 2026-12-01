#!/bin/sh
# Canais do BU 2026-t2 (sistema de resultados x dados abertos) e confere 2022-t1/t2 contra base_2022, UF a UF.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
PY=.venv-report/Scripts/python
echo "== canais $(date '+%d/%m %H:%M')"
$PY scripts/varredura_forense_bu.py canais 2026-t2; echo "rc canais=$?"
for p in 2022-t1 2022-t2; do
  for uf in $(ls research/bu_urna/$p); do
    [ -d research/bu_urna/$p/$uf ] || continue
    echo "== confere $p $uf"
    $PY scripts/varredura_forense_bu.py confere $p --ufs $uf; echo "rc $p $uf=$?"
  done
done
echo "== fim $(date '+%d/%m %H:%M')"
