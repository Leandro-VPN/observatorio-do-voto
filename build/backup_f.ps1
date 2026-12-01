# Cópia de segurança de E:\voto para F:\voto (segundo HD). Só copia; não apaga nada no destino. Retomável: rodar de novo pula o que
# já está igual. Primeiro o que não se refaz por download (código local, fechamentos, bases das passadas, integridade, relatórios);
# depois a árvore inteira. Fica de fora api.env.txt (credencial). Log: E:\voto\build\backup_f.log
$ErrorActionPreference = 'Continue'
$log = 'E:\voto\build\backup_f.log'
$comum = @('/E', '/XJ', '/R:1', '/W:2', '/MT:4', '/NP', '/NFL', '/NDL', '/XF', 'api.env.txt', "/LOG+:$log")
function Copia($de, $para) {
    Add-Content $log "== $(Get-Date -Format 'dd/MM HH:mm') inicio $de"
    $p = Start-Process robocopy -ArgumentList (@("`"$de`"", "`"$para`"") + $comum) -PassThru -NoNewWindow
    $null = $p.Handle                      # sem isto o ExitCode volta vazio depois do WaitForExit
    $p.PriorityClass = 'BelowNormal'
    $p.WaitForExit()
    Add-Content $log "== $(Get-Date -Format 'dd/MM HH:mm') fim $de codigo $($p.ExitCode) (menor que 8 = sem falha)"
    "$de codigo $($p.ExitCode)"
}
foreach ($d in 'build', 'scripts', 'src', 'tests_report', 'relatorios', 'research\varredura_forense', 'research\integridade', 'research\verificacao_baixados') {
    Copia "E:\voto\$d" "F:\voto\$d"
}
Copia 'E:\voto' 'F:\voto'
Add-Content $log "== $(Get-Date -Format 'dd/MM HH:mm') BACKUP CONCLUIDO"
