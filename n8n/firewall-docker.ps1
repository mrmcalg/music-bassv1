# Ejecutar como Administrador (PowerShell):  .\firewall-docker.ps1
# Deja los puertos de M01 (7756), M02 (8000) y M03 (8010) alcanzables SOLO desde las
# redes internas de Docker. Desde tu LAN/WiFi no entra nadie: Windows bloquea por defecto
# todo lo entrante que no tenga una regla Allow.
#
# Rango remoto permitido:
#   172.16.0.0/12   bridge de Docker y vEthernet de WSL2
#   192.168.65.0/24 red interna de Docker Desktop (host.docker.internal)
# Si tu LAN usa uno de estos rangos, cambia $docker o la subred de tu router.

$ErrorActionPreference = "Stop"
$ports  = "7756,8000,8010"
$docker = @("172.16.0.0/12", "192.168.65.0/24")
$name   = "BassTab-solo-Docker"

Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName $name -Direction Inbound -Action Allow -Protocol TCP `
    -LocalPort $ports.Split(",") -RemoteAddress $docker -Profile Any | Out-Null
Write-Host "Regla '$name' creada: puertos $ports solo desde $($docker -join ', ')."

# Python suele crear su propia regla Allow (la ventana "permitir acceso") abierta a toda la red.
# Esa regla anula el aislamiento: revisala y desactivala.
$abiertas = Get-NetFirewallRule -Direction Inbound -Action Allow -Enabled True |
    Where-Object { $_.DisplayName -match "python" } |
    ForEach-Object {
        $app = ($_ | Get-NetFirewallApplicationFilter).Program
        $adr = ($_ | Get-NetFirewallAddressFilter).RemoteAddress
        [pscustomobject]@{ Nombre = $_.DisplayName; Perfil = $_.Profile; Programa = $app; Remoto = ($adr -join ",") }
    }
if ($abiertas) {
    Write-Host "`nReglas de Python que abren el acceso a TODA la red (desactivalas):"
    $abiertas | Format-Table -AutoSize
    Write-Host 'Para desactivar una:  Disable-NetFirewallRule -DisplayName "<Nombre>"'
} else {
    Write-Host "No hay reglas Allow de Python abiertas a la red."
}
