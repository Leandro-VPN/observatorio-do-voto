# Cópia dos DADOS BAIXADOS DO TSE de E:\voto para o HD externo G:\voto. Só dados: nada de código (o código fica no git),
# nada de bases derivadas pelos scripts, nada de relatórios. Só copia; não apaga nada no destino. Retomável: rodar de novo
# pula o que já está igual. Log: E:\voto\build\backup_g.log
#
# Entra o que só se refaz falando com o TSE (ou outra fonte oficial): logs, assinaturas, BUs, zips e catálogos oficiais,
# coletas do 2º turno de 2026, RDV por seção, e os comprovantes desses downloads (recibos, conferência por CRC, inventário).
# Fica de fora o que os scripts refazem a partir disso: analysis, anomalias_2t, contingencia, janelas_horario, padroes_2t,
# varredura_forense, integridade\resultado*, relatorios (menos relatorios\disco).
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File E:\voto\build\backup_g.ps1
$ErrorActionPreference = 'Continue'
$origem, $destino, $rotulo = 'E:\voto', 'G:\voto', 'HD USB'
$log = 'E:\voto\build\backup_g.log'
$vol = Get-Volume -DriveLetter G -ErrorAction SilentlyContinue
if (-not $vol -or $vol.FileSystemLabel -ne $rotulo) { "G: ausente ou com outro rótulo (esperado '$rotulo'): nada foi copiado"; exit 2 }
$comum = @('/E', '/XJ', '/R:1', '/W:2', '/MT:4', '/NP', '/NFL', '/NDL', '/XF', 'api.env.txt', '*.key', "/LOG+:$log")
function Copia($rel) {
    Add-Content $log "== $(Get-Date -Format 'dd/MM HH:mm') inicio $rel"
    $p = Start-Process robocopy -ArgumentList (@("`"$origem\$rel`"", "`"$destino\$rel`"") + $comum) -PassThru -NoNewWindow
    $null = $p.Handle                      # sem isto o ExitCode volta vazio depois do WaitForExit
    $p.PriorityClass = 'BelowNormal'
    $p.WaitForExit()
    Add-Content $log "== $(Get-Date -Format 'dd/MM HH:mm') fim $rel codigo $($p.ExitCode) (menor que 8 = sem falha)"
    "$(Get-Date -Format 'dd/MM HH:mm') $rel codigo $($p.ExitCode)"
}
# primeiro o pequeno (comprovantes e fontes avulsas), depois BUs e assinaturas, por fim os logs (o grosso do volume)
$pastas = 'relatorios\disco', 'research\recibos_logs_locais', 'research\verificacao_baixados', 'research\integridade\ac',
          'research\integridade\tse_doc', 'research\references', 'research\ibge', 'research\boca_de_urna_gerp',
          'research\catalogo-2014-2018', 'research\catalogo-municipais', 'research\eleitorado', 'research\perfil',
          'research\ceft', 'research\bu', 'research\rdv_gatilho', 'research\bu_urna', 'research\assinaturas',
          'research\segundo_turno_2026', 'research\piloto-ba-2022-t2', 'research\bahia-presidente-2022-2026',
          'research\estados', 'research\municipais'
foreach ($d in $pastas) {
    if (Test-Path "$origem\$d") { Copia $d } else { "$d não existe na origem" }
}
Add-Content $log "== $(Get-Date -Format 'dd/MM HH:mm') BACKUP G CONCLUIDO"
'BACKUP G CONCLUIDO'
