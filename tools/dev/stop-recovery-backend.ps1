param([ValidateSet('test','formal')][string]$Mode='test')
$ErrorActionPreference='Stop'
$repoRoot=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$recordFile=Join-Path $repoRoot "database/recovery-local/backend-$Mode-process.json"
if(-not(Test-Path -LiteralPath $recordFile)){Write-Output 'No owned backend process record';return}
$record=Get-Content -LiteralPath $recordFile -Raw | ConvertFrom-Json
$all=@(Get-CimInstance Win32_Process)
$parent=$all | Where-Object ProcessId -eq $record.pid
if(-not $parent){Write-Output 'Owned backend already stopped';return}
$tree=@($parent);$front=@($parent.ProcessId)
while($front.Count -gt 0){
    $next=@($all | Where-Object {$_.ParentProcessId -in $front -and $_.ProcessId -notin $tree.ProcessId})
    $tree+=$next
    $front=@($next | ForEach-Object {$_.ProcessId})
}
foreach($item in $tree){
    if($item.Name -ne 'conhost.exe' -and $item.CommandLine -notmatch 'recovery_runtime.py|run_recovery_backend.py'){
        throw 'Unexpected process in owned backend tree; nothing stopped'
    }
}
[array]::Reverse($tree)
foreach($item in $tree){if($item.Name -eq 'python.exe'){Stop-Process -Id $item.ProcessId -ErrorAction SilentlyContinue}}
Write-Output "Stopped owned $Mode backend only"
