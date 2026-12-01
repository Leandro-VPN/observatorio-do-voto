#!/bin/sh
# Refaz as saídas de relatorios/verificacoes/padroes_2t (teste cego, análise aberta, relatório) — não tinham sido refeitas depois
# da perda do F: (só coleta_2026 e base) — e, em seguida, o relatório do gatilho no RDV, que lê detectores_por_uf.csv.
# Log: build/cadeia_padroes.log; etapas em build/pad_<nome>.log.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts"
PY=.venv-report/Scripts/python.exe
L=build/cadeia_padroes.log
etapa() {
  n=$1; shift
  grep -q "^   ok $n " $L 2>/dev/null && { echo "   (já ok) $n" >> $L; return 0; }
  echo "== $n $(date '+%d/%m %H:%M')" >> $L
  $PY "$@" >> build/pad_$n.log 2>&1 && { echo "   ok $n $(date '+%d/%m %H:%M')" >> $L; return 0; }
  echo "   FALHOU $n rc=$?" >> $L; return 1
}
echo "== início $(date '+%d/%m %H:%M')" >> $L
etapa cego_prepara scripts/padroes_2t.py cego_prepara && etapa cego_avalia scripts/padroes_2t.py cego_avalia && etapa cego_abre scripts/padroes_2t.py cego_abre
for p in detectores alegacoes curvas espelho vizinhas origem transferencias montecarlo idosos idosos_cruza; do
  etapa aberta_$p scripts/padroes_aberta.py $p
done
etapa relatorio scripts/make_padroes_report.py
if etapa rdv_relatorio scripts/make_rdv_gatilho_report.py; then
  grep -q "^   ok rdv_relatorio " build/cadeia_integridade.log || echo "   ok rdv_relatorio $(date '+%d/%m %H:%M') (pela cadeia_padroes)" >> build/cadeia_integridade.log
fi
echo "== fim $(date '+%d/%m %H:%M')" >> $L
