#!/bin/sh
# Noite de 11 para 12/11/2026 (máquina dedicada). Ordem do mapa de dependências; etapas de log uma por vez no HD.
# Cada etapa grava em build/noite_<nome>.log; até 3 tentativas (as etapas retomam pelo próprio cache).
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
PY=.venv-report/Scripts/python.exe
L=build/cadeia_noite.log
etapa() {  # etapa <nome> <args...>
  n=$1; shift
  for i in 1 2 3; do
    echo "== $n tentativa $i $(date '+%d/%m %H:%M')" >> $L
    $PY "$@" >> build/noite_$n.log 2>&1 && { echo "   ok $n $(date '+%d/%m %H:%M')" >> $L; return 0; }
    echo "   rc=$? $n" >> $L; sleep 60
  done
  echo "   FALHOU $n" >> $L; return 1
}
echo "== início $(date '+%d/%m %H:%M')" >> $L
sh build/cadeia_conferencia.sh
etapa ultimo_voto scripts/ultimo_voto_2026t2.py
etapa anomalias_secoes scripts/anomalias_2t.py secoes
etapa anomalias_logs_grupos scripts/anomalias_logs.py grupos
etapa anomalias_logs_coleta scripts/anomalias_logs.py coleta
etapa anomalias_logs_compara scripts/anomalias_logs.py compara
etapa anomalias_logs_controle2022 scripts/anomalias_logs.py controle_2022
etapa janelas_coleta_2026 scripts/janelas_horario.py coleta 2026 3
etapa janelas_corrige_2026 scripts/janelas_horario.py coleta_corrige 2026
etapa janelas_coleta_2022 scripts/janelas_horario.py coleta 2022 3
etapa janelas_corrige_2022 scripts/janelas_horario.py coleta_corrige 2022
etapa eleitorado scripts/eleitorado_populacao.py
echo "== fim $(date '+%d/%m %H:%M')" >> $L
