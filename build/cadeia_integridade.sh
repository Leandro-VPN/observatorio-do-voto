#!/bin/sh
# Integridade de todas as urnas com log no HD (rede: zips de dados abertos por HTTP Range), T2 2026, relatório,
# cadência, logs de exemplo e gatilho do RDV — "como antes". Log: build/cadeia_integridade.log; etapas em build/int_<nome>.log.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts" AUDITABR_LOG_MERGE=0
PY=.venv-report/Scripts/python.exe
L=build/cadeia_integridade.log
etapa() {
  n=$1; shift
  grep -q "^   ok $n " $L 2>/dev/null && { echo "   (já ok) $n" >> $L; return 0; }  # retomada após queda: pula etapa já concluída
  for i in 1 2 3; do
    echo "== $n tentativa $i $(date '+%d/%m %H:%M')" >> $L
    $PY "$@" >> build/int_$n.log 2>&1 && { echo "   ok $n $(date '+%d/%m %H:%M')" >> $L; return 0; }
    echo "   rc=$? $n" >> $L; sleep 60
  done
  echo "   FALHOU $n" >> $L; return 1
}
echo "== início $(date '+%d/%m %H:%M')" >> $L
# as mesmas 55 raízes de 26/10 (regra original: remote-inventory.json + logs/); SE/2022-t1 é de nov/2026 e fica fora
ls -d research/estados/*/20* research/bahia-presidente-2022-2026/20*-t* research/municipais/*/2024-t* research/piloto-ba-2022-t2 | while read d; do
  [ -f "$d/remote-inventory.json" ] && [ -d "$d/logs" ] && echo "$d"; done | grep -v '^research/estados/SE/2022-t1$' > build/integridade_roots.txt
echo "   raízes: $(wc -l < build/integridade_roots.txt)" >> $L
etapa zips scripts/integridade_check.py zips $(cat build/integridade_roots.txt) --workers 6
# T2: os -vota.vsc já estão no HD (research/assinaturas/2026-t2, 401.869 de 401.869; amostra de 84 = byte a byte iguais
# aos do sistema de resultados em 13/11). Liga-os (hardlink) onde o script os reaproveita, em vez de baixar 400 mil arquivos.
if ! grep -q "^   ok t2_semente " $L; then
  # 13/11 15:05: o laço de `ln` (um processo por arquivo) levaria ~6 h; um processo Python faz os hardlinks
  r=$(.venv-report/Scripts/python.exe build/liga_vsc_t2.py 2>>build/int_t2_semente.log | tee -a build/int_t2_semente.log | tail -n 1)
  case "$r" in "total vsc 401869 "*) echo "   ok t2_semente $(date '+%d/%m %H:%M') ($r)" >> $L ;;
    *) echo "   FALHOU t2_semente $(date '+%d/%m %H:%M') ($r)" >> $L; exit 1 ;; esac  # sem os 401.869 vsc o t2 baixaria do TSE
fi
etapa t2 scripts/integridade_check.py t2 BA CE MG PA PB PE PI PR RJ RN RS SC SE SP --threads 8
etapa relatorio scripts/make_integridade_report.py
etapa cadencia scripts/verifica_cadencia.py
etapa cadencia_relatorio scripts/make_cadencia_report.py
etapa logs_exemplo scripts/export_logs_exemplo.py
etapa logs_exemplo_bu scripts/verifica_log_bu_exemplo.py
etapa logs_exemplo_auditoria scripts/verifica_auditoria_logs_exemplo.py
mkdir -p research/rdv_gatilho
etapa rdv_coleta scripts/rdv_gatilho.py coleta
etapa rdv_analisa scripts/rdv_gatilho.py analisa
etapa rdv_relatorio scripts/make_rdv_gatilho_report.py
echo "== fim $(date '+%d/%m %H:%M')" >> $L
