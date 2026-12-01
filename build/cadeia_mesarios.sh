#!/bin/sh
# Eventos de mesário com título nos logs (scripts/mesarios_titulos.py), 2026-t2 e 2026-t1; depois 2022-t2 para comparação.
# Verificação acrescentada em 24/11 (esclarecimento da Justiça Eleitoral de 23/11 sobre títulos repetidos). Espera a
# conferência do 2º turno da integridade terminar (evita três leituras pesadas no HD). Log: build/cadeia_mesarios.log.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
PY=.venv-report/Scripts/python.exe
L=build/cadeia_mesarios.log
until grep -qE "^   (ok|FALHOU) t2 " build/cadeia_integridade.log 2>/dev/null; do sleep 120; done
etapa() {
  n=$1; shift
  grep -q "^   ok $n " $L 2>/dev/null && { echo "   (já ok) $n" >> $L; return 0; }
  for i in 1 2 3; do
    echo "== $n tentativa $i $(date '+%d/%m %H:%M')" >> $L
    $PY "$@" >> build/mes_$n.log 2>&1 && { echo "   ok $n $(date '+%d/%m %H:%M')" >> $L; return 0; }
    echo "   rc=$? $n" >> $L; sleep 60
  done
  echo "   FALHOU $n" >> $L; return 1
}
echo "== início $(date '+%d/%m %H:%M')" >> $L
for p in 2026-t2 2026-t1 2022-t2; do
  etapa passada_$p scripts/mesarios_titulos.py passada $p --procs 4
done
echo "== fim $(date '+%d/%m %H:%M')" >> $L
