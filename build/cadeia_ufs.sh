#!/bin/sh
# Rodadas por UF "como antes" (out/2026): leitor de logs antigo (só o primeiro nível), mesmos argumentos das rodadas originais.
# Espera a cadeia da noite (HD) e o download dos BWEB terminarem. Log: build/cadeia_ufs.log; cada etapa em build/ufs_<nome>.log.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts" AUDITABR_LOG_MERGE=0
PY=.venv-report/Scripts/python.exe
L=build/cadeia_ufs.log
until grep -q "^== fim" build/cadeia_noite.log 2>/dev/null && grep -q "^== fim" build/prepare_ufs.log 2>/dev/null; do sleep 120; done
etapa() {  # etapa <nome> <args...>
  n=$1; shift
  grep -q "^   ok $n " $L 2>/dev/null && { echo "   (já ok) $n" >> $L; return 0; }  # retomada após queda: pula etapa já concluída
  for i in 1 2 3; do
    echo "== $n tentativa $i $(date '+%d/%m %H:%M')" >> $L
    $PY "$@" >> build/ufs_$n.log 2>&1 && { echo "   ok $n $(date '+%d/%m %H:%M')" >> $L; return 0; }
    echo "   rc=$? $n" >> $L; sleep 60
  done
  echo "   FALHOU $n" >> $L; return 1
}
echo "== início $(date '+%d/%m %H:%M')" >> $L
etapa uf_SP scripts/uf_pipeline.py --uf SP --workers 5
for u in MG PR PE PA RJ RS CE SC MA; do etapa uf_$u scripts/uf_pipeline.py --uf $u --workers 3; done
for u in BA SP MG RJ PR RS PE CE PA SC MA; do etapa mun_$u scripts/mun_logs_pipeline.py --uf $u --workers 3; done
etapa office_prefeito_2024 scripts/analyze_office.py --offices PREFEITO --years 2024
etapa office_prefeito_2024_MA -c "import analyze_office as AO; [print('PREFEITO 2024', t, 'MA', AO.analyze('MA', 2024, t, 'PREFEITO'), flush=True) for t in (1, 2)]"
echo "== fim $(date '+%d/%m %H:%M')" >> $L
