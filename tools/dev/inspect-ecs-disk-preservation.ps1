$ErrorActionPreference='Stop'
if([Environment]::MachineName -ine 'iZ0dl9wqchaem0Z'){throw 'Unexpected ECS'}
$known=@('C:\Windows','C:\Program Files','C:\Program Files (x86)','C:\ProgramData','C:\Users','C:\BusMind','C:\BusMindRecovery','C:\PerfLogs','C:\$Recycle.Bin','C:\System Volume Information','C:\Documents and Settings','C:\Recovery')
$rootItems=@(Get-ChildItem -LiteralPath 'C:\' -Force -ErrorAction SilentlyContinue)
$unknown=@($rootItems | Where-Object { $_.PSIsContainer -and $_.FullName -notin $known })
$profiles=@('Desktop','Documents','Downloads') | ForEach-Object {
    $path=Join-Path 'C:\Users\Administrator' $_
    $files=@(Get-ChildItem -LiteralPath $path -Recurse -File -Force -ErrorAction SilentlyContinue)
    [pscustomobject]@{Category=$_;FileCount=$files.Count;Bytes=($files | Measure-Object Length -Sum).Sum}
}
[pscustomobject]@{
    CheckedAt=(Get-Date).ToString('o')
    Hostname=[Environment]::MachineName
    CDrive=(Get-Volume -DriveLetter C | Select-Object Size,SizeRemaining)
    AdministratorUserFolders=@($profiles)
    OtherTopLevelDirectoryCount=$unknown.Count
    Note='Counts do not prove that files are disposable. Owner must review before reinstall.'
} | ConvertTo-Json -Depth 5
