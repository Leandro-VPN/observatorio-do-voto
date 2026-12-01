#!/bin/sh
# BA (piloto 2022-T2 e presidente 2022/2026 T1), reidentificação, reanálise, contingência, voto não registrado e fiscalização,
# "como antes" (leitor de logs antigo). Espera cadeia_ufs.sh e a parte de rede da BA. Log: build/cadeia_ba.log; etapas em build/ba_<nome>.log.
cd /e/voto
export PYTHONIOENCODING=utf-8 PYTHONPATH="src;scripts" AUDITABR_LOG_MERGE=0
PY=.venv-report/Scripts/python.exe
L=build/cadeia_ba.log
until grep -q "^== fim" build/cadeia_ufs.log 2>/dev/null && grep -q "^== fim" build/ba_rede.log 2>/dev/null; do sleep 120; done
etapa() {
  n=$1; shift
  grep -q "^   ok $n " $L 2>/dev/null && { echo "   (já ok) $n" >> $L; return 0; }  # retomada após queda: pula etapa já concluída
  for i in 1 2 3; do
    echo "== $n tentativa $i $(date '+%d/%m %H:%M')" >> $L
    $PY "$@" >> build/ba_$n.log 2>&1 && { echo "   ok $n $(date '+%d/%m %H:%M')" >> $L; return 0; }
    echo "   rc=$? $n" >> $L; sleep 60
  done
  echo "   FALHOU $n" >> $L; return 1
}
echo "== início $(date '+%d/%m %H:%M')" >> $L
P=research/piloto-ba-2022-t2
etapa piloto_coleta_logs scripts/collect_pilot_logs.py
etapa piloto_processa scripts/process_pilot_logs.py
etapa piloto_operacoes scripts/analyze_pilot_operations.py
etapa piloto_baseline scripts/export_pilot_baseline.py
if [ ! -f $P/national-reference.json ]; then  # original (16/10, 591 bytes) perdido com o F:; só entra no texto do summary/RELATORIO
  $PY - <<'PYEOF'
import json
from pathlib import Path
from auditabr.utils import utcnow
Path('research/piloto-ba-2022-t2/national-reference.json').write_text(json.dumps({
    'source': 'TSE, resultado nacional do 2º turno de 2022 para presidente (Lula 60.345.999; Jair Bolsonaro 58.206.354) — '
              'arquivo RECONSTRUÍDO em 11/11/2026: o original de 16/10/2026 se perdeu com o disco F:; totais conferidos com a soma '
              'por seção do BWEB (research/padroes_2t/base_2022.parquet)',
    'reconstruido': True, 'reconstruido_em': utcnow(), 'ano': 2022, 'turno': 2, 'cargo': 'PRESIDENTE',
    'votos': {'13': 60345999, '22': 58206354}}, ensure_ascii=False, indent=2), encoding='utf-8')
PYEOF
  echo "   national-reference.json reconstruído" >> $L
fi
etapa piloto_relatorio scripts/report_pilot_operations.py
for e in 2022-t1 2026-t1; do etapa ba_coleta_$e scripts/collect_bahia_log_blocks.py --root research/bahia-presidente-2022-2026/$e --connections 6; done
etapa ba_processa_2022 scripts/process_bahia_document_logs.py --year 2022
etapa ba_processa_2026 scripts/process_bahia_document_logs.py --year 2026
etapa ba_analisa scripts/analyze_bahia_documents.py
U11="SP MG PR PE PA RJ RS CE SC MA"
PASTAS=""
for u in $U11; do for e in 2022-t1 2022-t2 2026-t1; do PASTAS="$PASTAS research/estados/$u/$e"; done; done
for u in BA $U11; do for e in 2024-t1 2024-t2; do PASTAS="$PASTAS research/municipais/$u/$e"; done; done
PASTAS="$PASTAS research/bahia-presidente-2022-2026/2022-t1 research/bahia-presidente-2022-2026/2026-t1"
etapa reidentifica scripts/reidentify_logs.py $PASTAS
etapa reanalisa scripts/reanalyze_with_logs.py
# MA entrou em 24/10, depois da lista fixa de reanalyze_with_logs.py: mesma reanálise para MA
etapa reanalisa_MA -c "
import uf_pipeline as U, analyze_office as AO
for y, t in [(2022, 1), (2022, 2), (2026, 1)]:
    U.analyze('MA', y, t, U.folder_for('MA', y, t)); print('P MA', y, t, 'ok', flush=True)
for office, els in [('GOVERNADOR', [(2022, 1), (2022, 2), (2026, 1)]), ('PREFEITO', [(2024, 1), (2024, 2)])]:
    for y, t in els:
        d = AO.out_dir('MA', y, t, office)
        (d / 'summary.json').unlink(missing_ok=True)
        print(office, 'MA', y, t, AO.analyze('MA', y, t, office), flush=True)
"
CONT=""
for u in $U11; do for e in 2022-t1 2022-t2 2026-t1; do CONT="$CONT research/estados/$u/$e"; done; done
for u in BA $U11; do for e in 2024-t1 2024-t2; do [ "$u/$e" = "SC/2024-t2" ] || CONT="$CONT research/municipais/$u/$e"; done; done  # SC 2024-t2: zip sem urnas
CONT="$CONT research/bahia-presidente-2022-2026/2022-t1 research/bahia-presidente-2022-2026/2026-t1"
etapa contingencia scripts/extract_contingency_logs.py $CONT
etapa voto_nao_registrado scripts/scan_vote_not_registered.py research/municipais/BA/2024-t2 research/municipais/CE/2024-t2 research/municipais/MG/2024-t2 research/municipais/PA/2024-t2 research/municipais/PE/2024-t2 research/municipais/PR/2024-t2 research/municipais/RJ/2024-t2 research/municipais/RS/2024-t2 research/municipais/SP/2024-t2
etapa fiscalizacao scripts/make_fiscalizacao_study.py
echo "== fim $(date '+%d/%m %H:%M')" >> $L
