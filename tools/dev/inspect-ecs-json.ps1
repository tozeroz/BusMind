$ErrorActionPreference = 'Stop'
$os = Get-CimInstance Win32_OperatingSystem
$services = @(Get-Service | Where-Object { $_.Name -match 'mysql|maria|^sshd$' } |
    Select-Object Name, Status, StartType)
$ports = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalPort -in 22,3306,33060,3389 } | Select-Object LocalAddress,LocalPort)
$paths = @('C:\Program Files\MySQL', 'C:\BusMind', 'C:\BusMindRecovery') |
    ForEach-Object { [pscustomobject]@{ Path=$_; Exists=(Test-Path -LiteralPath $_) } }
[pscustomobject]@{
    Hostname=[Environment]::MachineName
    OS=$os.Caption; Version=$os.Version
    Services=$services; Ports=$ports
    Volumes=@(Get-Volume | Select-Object DriveLetter,FileSystem,Size,SizeRemaining)
    ExistingPaths=@($paths)
    VCRuntime=@('C:\Windows\System32\msvcp140.dll','C:\Windows\System32\vcruntime140_1.dll') |
        ForEach-Object { [pscustomobject]@{ Path=$_; Exists=(Test-Path -LiteralPath $_) } }
} | ConvertTo-Json -Depth 5
