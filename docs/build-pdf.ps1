# Genera un PDF a partir de una plantilla HTML de docs/.
#
#   CP1:       powershell -File docs/build-pdf.ps1 -Integrantes "A, B" -Out ..\CP1_Sofas_PC08.pdf
#   Entrega 2: powershell -File docs/build-pdf.ps1 -Template entrega2.html -Evidence evidencia-entrega2.txt `
#                  -Integrantes "A, B" -Out ..\Entrega2_Sofas_PC08.pdf
#
# Marcadores que se sustituyen:
#   {{INTEGRANTES}} {{TUNNEL_URL}} {{API_PASSWORD}} (alias {{MOCK_PASSWORD}}) {{CURL_EVIDENCE}}
#   {{CARD:clave}} / {{CARD:metrics.clave}}   valores de models/current/model_card.json
#   {{JSON:archivo.jpg}}                       respuesta real de /predict (docs/img/entrega2/respuestas.json)
#
# -SinCredenciales oculta la contrasena (copia para el repositorio):
#   powershell -File docs/build-pdf.ps1 -Template entrega2.html -Evidence evidencia-entrega2.txt `
#       -Integrantes "A, B" -SinCredenciales -Out docs/Entrega2_Sofas_PC08.pdf
param(
    [string]$Integrantes = '(completar)',
    [string]$Template = 'reporte.html',
    [string]$Evidence = 'evidencia-curl.txt',
    [string]$Out = (Join-Path $PSScriptRoot '..\..\CP1_Sofas_PC08.pdf'),
    [switch]$SinCredenciales
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$service = Join-Path $root 'inference-service'
$envFile = Join-Path $service '.env'
function EnvValue($name) {
    $line = Get-Content $envFile | Where-Object { $_ -match "^$name=" } | Select-Object -First 1
    if ($line) { return ($line -split '=', 2)[1].Trim().Trim('"') }
    return ''
}
$password = EnvValue 'API_PASSWORD'
if (-not $password) { $password = EnvValue 'MOCK_PASSWORD' }
if ($SinCredenciales) { $password = '********' }

# URL del tunel: dominio fijo de ngrok si esta configurado; si no, la URL
# aleatoria del Quick Tunnel de Cloudflare (cambia al reiniciar).
$domain = EnvValue 'NGROK_DOMAIN'
if ($domain) {
    $url = 'https://' + $domain.Replace('https://', '').TrimEnd('/')
} else {
    Push-Location $service
    $logs = docker compose logs quick-tunnel 2>&1 | Out-String
    Pop-Location
    $url = ([regex]::Matches($logs, 'https://[a-z0-9-]+\.trycloudflare\.com') | Select-Object -Last 1).Value
}
if (-not $url) { throw 'No se encontro la URL del tunel. Esta corriendo docker compose?' }

$enc = { param($s) [System.Net.WebUtility]::HtmlEncode($s) }
$curl = & $enc ((Get-Content (Join-Path $PSScriptRoot $Evidence) -Raw -Encoding utf8).TrimEnd())

$html = Get-Content (Join-Path $PSScriptRoot $Template) -Raw -Encoding utf8
$members = ($Integrantes -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ } |
    ForEach-Object { '<li>' + (& $enc $_) + '</li>' }) -join "`n"
$html = $html.Replace('{{INTEGRANTES}}', $members).
              Replace('{{TUNNEL_URL}}', $url).
              Replace('{{API_PASSWORD}}', $password).
              Replace('{{MOCK_PASSWORD}}', $password).
              Replace('{{CURL_EVIDENCE}}', $curl)
if ($SinCredenciales) {
    # Regex sin acentos: PowerShell 5.1 lee este script como ANSI
    $html = [regex]::Replace($html, 'contrase\S+ <code>\*{8}</code>', 'contrase&ntilde;a enviada al profesor por el canal del curso')
}

# Valores del modelo promovido
$cardPath = Join-Path $service 'models\current\model_card.json'
if (Test-Path $cardPath) {
    $card = Get-Content $cardPath -Raw -Encoding utf8 | ConvertFrom-Json
    $html = [regex]::Replace($html, '\{\{PCT:([a-z0-9_.]+)\}\}', {
        param($m)
        $v = $card
        foreach ($k in $m.Groups[1].Value.Split('.')) { $v = $v.$k }
        return ('{0:0} %' -f ([double]$v * 100))
    })
    $html = [regex]::Replace($html, '\{\{CARD:([a-z0-9_.]+)\}\}', {
        param($m)
        $v = $card
        foreach ($k in $m.Groups[1].Value.Split('.')) { $v = $v.$k }
        if ($v -is [double] -or $v -is [decimal]) { return ([math]::Round($v, 4)).ToString([Globalization.CultureInfo]::InvariantCulture) }
        return [string]$v
    })
}

# Respuestas reales de /predict
$respPath = Join-Path $PSScriptRoot 'img\entrega2\respuestas.json'
if (Test-Path $respPath) {
    $resp = Get-Content $respPath -Raw -Encoding utf8 | ConvertFrom-Json
    $html = [regex]::Replace($html, '\{\{JSON:([^}]+)\}\}', {
        param($m)
        $r = $resp.($m.Groups[1].Value)
        if (-not $r) { return '(sin respuesta)' }
        $keep = [ordered]@{ verdict = $r.verdict; confidence = $r.confidence; mode = $r.mode; detections = $r.detections;
                            image_size = $r.image_size; inference_ms = $r.inference_ms; model_version = $r.model_version }
        return & $enc (($keep | ConvertTo-Json -Depth 5 -Compress).Replace('},{', "},`n  {").Replace('"detections":[', "`"detections`":[`n  "))
    })
}

$final = Join-Path $PSScriptRoot ([IO.Path]::GetFileNameWithoutExtension($Template) + '.final.html')
[IO.File]::WriteAllText($final, $html, [Text.UTF8Encoding]::new($false))

$edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$outFull = [IO.Path]::GetFullPath($Out)
$fileUrl = 'file:///' + $final.Replace([char]92, [char]47)
if (Test-Path $outFull) { Remove-Item $outFull }
$edgeArgs = @('--headless=new', '--disable-gpu', '--no-pdf-header-footer', "--print-to-pdf=`"$outFull`"", $fileUrl)
Start-Process -FilePath $edge -ArgumentList $edgeArgs -Wait -WindowStyle Hidden
if (-not (Test-Path $outFull)) { throw 'Edge no genero el PDF' }
Write-Output "PDF: $outFull"
