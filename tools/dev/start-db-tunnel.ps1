$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $repoRoot

if (-not (Get-Command ssh -ErrorAction SilentlyContinue)) {
    throw 'ssh command not found. Install OpenSSH client first.'
}

Write-Host 'Opening SSH tunnel 127.0.0.1:3307 -> remote 3306 ...'
Write-Host 'Keep this window open while developing.'
$config = Join-Path $env:USERPROFILE '.ssh\config_busmind'
if (-not (Test-Path -LiteralPath $config)) {
    throw 'New ECS SSH config is missing. Restore your local SSH credentials first.'
}
ssh -F $config -N -o ExitOnForwardFailure=yes -L 127.0.0.1:3307:127.0.0.1:3306 busmind-linux-ecs
