# Run inside the NEW ECS console PowerShell. Read-only, no secrets are printed.
$ErrorActionPreference = 'Stop'
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, OSArchitecture
Get-Service sshd -ErrorAction SilentlyContinue | Select-Object Name, Status, StartType
Get-WindowsCapability -Online -Name 'OpenSSH.Server*' | Select-Object Name, State
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalPort -in 22, 3306, 3389 } |
    Select-Object LocalAddress, LocalPort
Get-Service -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -like '*mysql*' -or $_.Name -like '*maria*' } |
    Select-Object Name, Status, StartType
Get-Volume | Select-Object DriveLetter, FileSystem, Size, SizeRemaining
Write-Output 'Read-only inspection complete. Disk contents still require owner review before any reinstall.'
