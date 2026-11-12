# Genera el PDF del checkpoint a partir de docs/reporte.html.
# Uso: powershell -File docs/build-pdf.ps1 -Integrantes "Nombre 1, Nombre 2" [-Out ..\..\CP1_Equipo05_PC08.pdf]
param(
    [string]$Integrantes = '(completar)',
    [string]$Out = (Join-Path $PSScriptRoot '..\..\CP1_Sofas_PC08.pdf')
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$envFile = Join-Path $root 'mock-service\.env'
$password = ((Get-Content $envFile | Where-Object { $_ -match '^MOCK_PASSWORD=' }) -split '=', 2)[1]

# URL del tunel: dominio fijo de ngrok si esta configurado; si no, la URL
# aleatoria del Quick Tunnel de Cloudflare (cambia al reiniciar).
$domain = ((Get-Content $envFile | Where-Object { $_ -match '^NGROK_DOMAIN=' }) -split '=', 2)[1]
if ($domain) {
    $url = 'https://' + $domain.Trim().Trim('"').Replace('https://', '').TrimEnd('/')
} else {
    Push-Location (Join-Path $root 'mock-service')
    $logs = docker compose logs quick-tunnel 2>&1 | Out-String
    Pop-Location
    $url = ([regex]::Matches($logs, 'https://[a-z0-9-]+\.trycloudflare\.com') | Select-Object -Last 1).Value
}
if (-not $url) { throw 'No se encontro la URL del tunel. Esta corriendo docker compose?' }

$curl = (Get-Content (Join-Path $PSScriptRoot 'evidencia-curl.txt') -Raw -Encoding utf8)
$curl = [System.Net.WebUtility]::HtmlEncode($curl.TrimEnd())

$html = Get-Content (Join-Path $PSScriptRoot 'reporte.html') -Raw -Encoding utf8
# Un integrante por linea (separados por coma en el parametro)
$members = ($Integrantes -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ } |
    ForEach-Object { '<li>' + [System.Net.WebUtility]::HtmlEncode($_) + '</li>' }) -join "`n"
$html = $html.Replace('{{INTEGRANTES}}', $members).
              Replace('{{TUNNEL_URL}}', $url).
              Replace('{{MOCK_PASSWORD}}', $password).
              Replace('{{CURL_EVIDENCE}}', $curl)
$final = Join-Path $PSScriptRoot 'reporte.final.html'
[IO.File]::WriteAllText($final, $html, [Text.UTF8Encoding]::new($false))

$edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$outFull = [IO.Path]::GetFullPath($Out)
$fileUrl = 'file:///' + $final.Replace([char]92, [char]47)
if (Test-Path $outFull) { Remove-Item $outFull }
$edgeArgs = @('--headless=new', '--disable-gpu', '--no-pdf-header-footer', "--print-to-pdf=`"$outFull`"", $fileUrl)
Start-Process -FilePath $edge -ArgumentList $edgeArgs -Wait -WindowStyle Hidden
if (-not (Test-Path $outFull)) { throw 'Edge no genero el PDF' }
Write-Output "PDF: $outFull"
