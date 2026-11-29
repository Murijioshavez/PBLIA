# Captura de pantallas de la UI para el reporte, con Edge en modo headless
# controlado por el protocolo DevTools (sin dependencias externas).
#
#   powershell -File docs/capture-ui.ps1 -Paths "live?station=PC08=ui-en-vivo.png","inspections/442=ui-detalle.png"
param(
    [string]$Base = 'http://localhost:8001',
    [string]$Email = 'inspector@imacasa.test',
    [string]$Password = 'imacasa2026',
    [string[]]$Paths = @('live?station=PC08=ui-en-vivo.png'),
    [string]$OutDir = (Join-Path $PSScriptRoot 'img\entrega2'),
    [int]$Width = 1440,
    [int]$Height = 1100
)
$ErrorActionPreference = 'Stop'
$edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$port = 9333
$profileDir = Join-Path $env:TEMP 'imacasa-edge-capture'
$proc = Start-Process $edge -ArgumentList @('--headless=new', "--remote-debugging-port=$port", "--user-data-dir=$profileDir",
    "--window-size=$Width,$Height", '--force-color-profile=srgb', 'about:blank') -PassThru

try {
    $target = $null
    for ($i = 0; $i -lt 40 -and -not $target; $i++) {
        Start-Sleep -Milliseconds 300
        try { $target = (Invoke-RestMethod "http://127.0.0.1:$port/json") | Where-Object type -eq 'page' | Select-Object -First 1 } catch {}
    }
    $ws = [System.Net.WebSockets.ClientWebSocket]::new()
    $ws.ConnectAsync([Uri]$target.webSocketDebuggerUrl, [Threading.CancellationToken]::None).Wait()
    $script:id = 0

    function Send($method, $params = @{}) {
        $script:id++
        $msg = @{ id = $script:id; method = $method; params = $params } | ConvertTo-Json -Depth 10 -Compress
        $bytes = [Text.Encoding]::UTF8.GetBytes($msg)
        $ws.SendAsync([ArraySegment[byte]]::new($bytes), 'Text', $true, [Threading.CancellationToken]::None).Wait()
        $buf = New-Object byte[] 1048576
        while ($true) {
            $sb = [Text.StringBuilder]::new()
            do {
                $r = $ws.ReceiveAsync([ArraySegment[byte]]::new($buf), [Threading.CancellationToken]::None).Result
                [void]$sb.Append([Text.Encoding]::UTF8.GetString($buf, 0, $r.Count))
            } while (-not $r.EndOfMessage)
            $obj = $sb.ToString() | ConvertFrom-Json
            if ($obj.id -eq $script:id) { return $obj.result }
        }
    }
    function Eval($js) { return (Send 'Runtime.evaluate' @{ expression = $js; awaitPromise = $true; returnByValue = $true }).result.value }
    function Go($url) {
        [void](Send 'Page.navigate' @{ url = $url })
        for ($i = 0; $i -lt 40; $i++) { Start-Sleep -Milliseconds 400; if ((Eval 'document.readyState') -eq 'complete') { break } }
        Start-Sleep -Milliseconds 1800
    }

    [void](Send 'Page.enable')
    [void](Send 'Emulation.setDeviceMetricsOverride' @{ width = $Width; height = $Height; deviceScaleFactor = 1; mobile = $false })
    [void](Send 'Network.enable')
    [void](Send 'Network.setCookie' @{ name = 'appearance'; value = 'light'; url = $Base })
    [void](Send 'Emulation.setEmulatedMedia' @{ features = @(@{ name = 'prefers-color-scheme'; value = 'light' }) })

    Go "$Base/login"
    $login = @"
(async () => {
  const set = (sel, v) => { const el = document.querySelector(sel); const d = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
    d.set.call(el, v); el.dispatchEvent(new Event('input', { bubbles: true })); };
  set('input[type=email]', '$Email'); set('input[type=password]', '$Password');
  document.querySelector('button[type=submit]').click();
  for (let i = 0; i < 50 && !location.pathname.endsWith('/dashboard'); i++) await new Promise(r => setTimeout(r, 200));
  return location.pathname;
})()
"@
    $path = Eval $login
    $team = $path.Split('/')[1]
    Write-Output "logged in, team=$team"

    New-Item -ItemType Directory -Force $OutDir | Out-Null
    foreach ($spec in ($Paths -join ',').Split(',')) {
        $i = $spec.LastIndexOf('=')
        $rel, $file = $spec.Substring(0, $i), $spec.Substring($i + 1)
        Go "$Base/$team/$rel"
        $shot = Send 'Page.captureScreenshot' @{ format = 'png'; captureBeyondViewport = $false }
        [IO.File]::WriteAllBytes((Join-Path $OutDir $file), [Convert]::FromBase64String($shot.data))
        Write-Output "saved $file"
    }
    $ws.Dispose()
} finally {
    Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
}
