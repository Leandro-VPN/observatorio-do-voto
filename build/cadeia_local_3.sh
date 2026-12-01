#!/bin/sh
# Etapas locais leves após a fiscalização (sem rede): relógio da urna x recebimento, varredura de locais, fechamento e trocas,
# 100% no 2º turno. Log: build/cadeia_local_3.log; etapas em build/l3_<nome>.log.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts" AUDITABR_LOG_MERGE=0
PY=.venv-report/Scripts/python.exe
L=build/cadeia_local_3.log
etapa() {
  n=$1; shift
  grep -q "^   ok $n " $L 2>/dev/null && { echo "   (já ok) $n" >> $L; return 0; }
  for i in 1 2 3; do
    echo "== $n tentativa $i $(date '+%d/%m %H:%M')" >> $L
    $PY "$@" >> build/l3_$n.log 2>&1 && { echo "   ok $n $(date '+%d/%m %H:%M')" >> $L; return 0; }
    echo "   rc=$? $n" >> $L; sleep 60
  done
  echo "   FALHOU $n" >> $L; return 1
}
echo "== início $(date '+%d/%m %H:%M')" >> $L
etapa relogio scripts/verifica_relogio_recebimento.py
etapa varredura_locais scripts/make_varredura_locais.py
etapa closing_swaps scripts/make_closing_swaps_study.py
etapa cem_pct_coleta scripts/cem_pct_2t_anos.py coleta_2024
etapa cem_pct_analise scripts/cem_pct_2t_anos.py analise
echo "== fim $(date '+%d/%m %H:%M')" >> $L
