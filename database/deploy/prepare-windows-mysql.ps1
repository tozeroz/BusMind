$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if ([Environment]::MachineName -ine 'iZ0dl9wqchaem0Z') { throw 'Unexpected ECS hostname' }
if ((Get-CimInstance Win32_OperatingSystem).Caption -notmatch 'Windows Server 2022') { throw 'Unexpected OS' }
$stage = 'C:\BusMindRecovery'
$base = 'C:\BusMind'
$version = '8.4.13.1'
$zipName = "mysql-$version-winx64.zip"
$expectedMD5 = 'd05e97a33b1bb0f49d88f09447bc3f9c'
if (Get-Service | Where-Object { $_.Name -match 'mysql|maria' }) { throw 'Existing database service: inspect before installing' }
if (Get-NetTCPConnection -State Listen -LocalPort 3306 -ErrorAction SilentlyContinue) { throw 'Port 3306 already occupied' }
if ((Test-Path -LiteralPath $base) -and -not (Test-Path -LiteralPath "$stage\owned-stage.txt")) {
    throw 'Existing BusMind directory without recovery ownership marker'
}
New-Item -ItemType Directory -Force -Path $stage,"$stage\downloads","$stage\logs","$stage\secrets" | Out-Null
$admins = New-Object Security.Principal.SecurityIdentifier('S-1-5-32-544')
$system = New-Object Security.Principal.SecurityIdentifier('S-1-5-18')
$acl = New-Object Security.AccessControl.DirectorySecurity
$acl.SetAccessRuleProtection($true,$false)
$acl.SetOwner($admins)
foreach ($sid in @($admins,$system)) {
    $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow')))
}
Set-Acl -LiteralPath "$stage\secrets" -AclObject $acl
'BusMind recovery owns this deployment directory.' | Set-Content -LiteralPath "$stage\owned-stage.txt" -Encoding ASCII
if (-not (Test-Path 'C:\Windows\System32\vcruntime140_1.dll')) {
    $runtime = "$stage\downloads\vc_redist.x64.exe"
    Invoke-WebRequest -UseBasicParsing -Uri 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile $runtime
    $sig = Get-AuthenticodeSignature -LiteralPath $runtime
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Microsoft Corporation') { throw 'Runtime vendor signature validation failed' }
    $p = Start-Process -FilePath $runtime -ArgumentList '/install','/quiet','/norestart' -WindowStyle Hidden -Wait -PassThru
    if ($p.ExitCode -notin 0,3010) { throw "Runtime install failed: $($p.ExitCode)" }
    Write-Output "VC_RUNTIME_INSTALLED exit=$($p.ExitCode)"
}
$zip = "$stage\downloads\$zipName"
if (-not (Test-Path -LiteralPath $zip)) {
    Write-Output 'MYSQL_DOWNLOAD_STARTED'
    Invoke-WebRequest -UseBasicParsing -Uri "https://cdn.mysql.com/Downloads/MySQL-8.4/$zipName" -OutFile $zip
}
if ((Get-FileHash -LiteralPath $zip -Algorithm MD5).Hash -ine $expectedMD5) { throw 'MySQL archive checksum mismatch' }
$sha256 = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
New-Item -ItemType Directory -Force -Path $base,"$base\logs" | Out-Null
$server = "$base\mysql-$version-winx64\bin\mysqld.exe"
if (-not (Test-Path -LiteralPath $server)) { Expand-Archive -LiteralPath $zip -DestinationPath $base -Force }
& $server --version
if ($LASTEXITCODE -ne 0) { throw 'mysqld runtime check failed' }
[pscustomobject]@{ Version=$version; ArchiveSHA256=$sha256; VendorMD5=$expectedMD5; PreparedAt=(Get-Date).ToString('o') } |
    ConvertTo-Json | Set-Content -LiteralPath "$stage\package-evidence.json" -Encoding UTF8
Write-Output 'MYSQL_PACKAGE_PREPARED'
