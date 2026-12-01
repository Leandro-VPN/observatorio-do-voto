#!/bin/sh
# Uso: espera_etapa.sh [log]. Sai quando o log da cadeia (padrão cadeia_noite.log) ganha uma nova linha de término de etapa (ok/FALHOU/fim) ou quando a cadeia some.
L=${1:-/e/voto/build/cadeia_noite.log}
n0=$(grep -c -E "^   (ok|FALHOU)|^== fim" $L)
while true; do
  n=$(grep -c -E "^   (ok|FALHOU)|^== fim" $L)
  [ "$n" -gt "$n0" ] && { grep -E "^   (ok|FALHOU|rc=)|^== fim" $L | tail -3; exit 0; }
  sleep 60
done
