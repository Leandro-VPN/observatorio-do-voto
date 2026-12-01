# Vigia do Wi-Fi: a cada 20 s confere se a interface está conectada; se não estiver, manda reconectar ao mesmo perfil.
# Não muda nenhuma configuração; só chama "netsh wlan connect". Log: E:\voto\build\wifi_vigia.log (sem o nome da rede).
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File E:\voto\build\wifi_vigia.ps1
$log = 'E:\voto\build\wifi_vigia.log'
function Estado {
    $t = netsh wlan show interfaces
    $perfil = ($t | Select-String -Pattern '^\s+Perfil\s+:\s*(.+)$' | Select-Object -First 1)
    $est = ($t | Select-String -Pattern '^\s+Estado\s+:\s*(.+)$' | Select-Object -First 1)
    [pscustomobject]@{ Perfil = $(if ($perfil) { $perfil.Matches.Groups[1].Value.Trim() } else { $null })
                       Estado = $(if ($est) { $est.Matches.Groups[1].Value.Trim() } else { 'desconhecido' }) }
}
$alvo = (Estado).Perfil
if (-not $alvo) { Add-Content $log "$(Get-Date -Format 'dd/MM HH:mm:ss') sem perfil conectado na partida; vigia nao iniciada"; exit 1 }
Add-Content $log "$(Get-Date -Format 'dd/MM HH:mm:ss') vigia iniciada"
$quedas = 0
while ($true) {
    Start-Sleep -Seconds 20
    $e = Estado
    if ($e.Estado -notmatch '^Conectado') {
        $quedas++
        Add-Content $log "$(Get-Date -Format 'dd/MM HH:mm:ss') queda $quedas (estado: $($e.Estado)); reconectando"
        netsh wlan connect name="$alvo" | Out-Null
        Start-Sleep -Seconds 10
        Add-Content $log "$(Get-Date -Format 'dd/MM HH:mm:ss') depois da tentativa: $((Estado).Estado)"
    }
}
