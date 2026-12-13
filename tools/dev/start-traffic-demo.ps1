param([switch]$CaptureFresh)
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$python = Join-Path $repoRoot '.venv\Scripts\python.exe'
$capture = Join-Path $repoRoot 'data\raw\traffic-demo\orchard.json'
$logDir = Join-Path $repoRoot '.tmp\traffic-demo'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

function Test-LocalPort([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try { $client.Connect('127.0.0.1', $Port); return $true }
    catch { return $false }
    finally { $client.Dispose() }
}

if (-not (Test-LocalPort 3307)) {
    $config = Join-Path $env:USERPROFILE '.ssh\config_busmind'
    if (-not (Test-Path -LiteralPath $config)) { throw 'Missing existing BusMind SSH config.' }
    Start-Process -FilePath 'ssh.exe' -ArgumentList @('-F', $config, '-N', '-o', 'BatchMode=yes', '-o', 'ExitOnForwardFailure=yes', '-L', '127.0.0.1:3307:127.0.0.1:3306', 'busmind-linux-ecs') -WindowStyle Hidden -RedirectStandardError (Join-Path $logDir 'tunnel.err.log')
    for ($attempt = 0; $attempt -lt 20 -and -not (Test-LocalPort 3307); $attempt++) { Start-Sleep -Milliseconds 500 }
    if (-not (Test-LocalPort 3307)) { throw 'Database tunnel did not start; see .tmp/traffic-demo/tunnel.err.log.' }
}

if (-not (Test-Path -LiteralPath $capture) -or $CaptureFresh) {
    if (-not (Test-LocalPort 8001)) {
        throw 'Start the normal backend first, then run tools/prepare_traffic_demo.py --max-pages 40. Stop that backend and rerun this launcher.'
    }
    Push-Location $repoRoot
    try {
        & $python tools/prepare_traffic_demo.py --max-pages 40 --reuse-geometry
        if ($LASTEXITCODE -ne 0) { throw 'Official traffic capture failed; existing snapshot was preserved.' }
    } finally { Pop-Location }
}

$env:BUSMIND_TRAFFIC_REPLAY_FILE = $capture
if (-not (Test-LocalPort 8001)) {
    Start-Process -FilePath $python -ArgumentList @('tools/run_recovery_backend.py', '--shared-env', '--port', '8001') -WorkingDirectory $repoRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'backend.out.log') -RedirectStandardError (Join-Path $logDir 'backend.err.log')
    for ($attempt = 0; $attempt -lt 40 -and -not (Test-LocalPort 8001); $attempt++) { Start-Sleep -Milliseconds 500 }
}
$captureMeta = Get-Content -Raw -LiteralPath $capture | ConvertFrom-Json
$probeSegment = $captureMeta.route_geometries.PSObject.Properties.Name | Select-Object -First 1
$probe = Invoke-RestMethod "http://127.0.0.1:8001/api/v1/map/traffic-heatmap?segment_id=$probeSegment" -TimeoutSec 30
if (-not $probe.data.replay) {
    throw 'Port 8001 is occupied by a normal backend. Stop that backend and rerun this launcher to enable labelled replay.'
}
if (-not (Test-LocalPort 5173)) {
    $node = (Get-Command node.exe).Source
    Start-Process -FilePath $node -ArgumentList @('node_modules/vite/bin/vite.js', '--configLoader', 'runner', '--host', '127.0.0.1', '--port', '5173') -WorkingDirectory (Join-Path $repoRoot 'frontend') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'frontend.out.log') -RedirectStandardError (Join-Path $logDir 'frontend.err.log')
}
Write-Host 'Demo: http://127.0.0.1:5173/home'
Write-Host "Origin: $($captureMeta.origin.station_name) ($($captureMeta.origin.station_code)); destination: $($captureMeta.destination.station_name) ($($captureMeta.destination.station_code))."
Write-Host "Official capture time: $($captureMeta.observed_at)"
Write-Host 'Traffic uses an explicitly timestamped official-data replay; no shared DB traffic is overwritten.'
