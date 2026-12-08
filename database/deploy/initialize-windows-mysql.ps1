$ErrorActionPreference = 'Stop'
if ([Environment]::MachineName -ine 'iZ0dl9wqchaem0Z') { throw 'Unexpected ECS hostname' }
. 'C:\BusMindRecovery\mysql-admin-common.ps1'
$stage = 'C:\BusMindRecovery'
$base = 'C:\BusMind'
$server = "$base\mysql-8.4.13.1-winx64\bin\mysqld.exe"
$dataDir = "$base\mysql-data"
if (-not (Test-Path "$stage\package-evidence.json")) { throw 'Official package not prepared' }
if (Get-Service -Name BusMindMySQL -ErrorAction SilentlyContinue) { throw 'Service already exists: inspect instead of reinitializing' }
if ((Test-Path $dataDir) -and (Get-ChildItem -LiteralPath $dataDir -Force)) { throw 'Data directory not empty: initialization prohibited' }
$app = Get-Content -LiteralPath "$stage\secrets\app.json" -Raw | ConvertFrom-Json
if ($app.username -ne 'busmind_app' -or $app.password -notmatch '^[a-f0-9]{48}$') { throw 'Unexpected app credential contract' }
$admins = New-Object Security.Principal.SecurityIdentifier('S-1-5-32-544')
$system = New-Object Security.Principal.SecurityIdentifier('S-1-5-18')
$acl = New-Object Security.AccessControl.DirectorySecurity
$acl.SetAccessRuleProtection($true,$false)
$acl.SetOwner($admins)
foreach ($sid in @($admins,$system)) {
    $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow')))
}
Set-Acl -LiteralPath $base -AclObject $acl
New-Item -ItemType Directory -Force -Path $dataDir,"$base\logs" | Out-Null
$ini = @"
[mysqld]
basedir=C:/BusMind/mysql-8.4.13.1-winx64
datadir=C:/BusMind/mysql-data
port=3306
bind-address=127.0.0.1
mysqlx=OFF
character-set-server=utf8mb4
collation-server=utf8mb4_unicode_ci
default-time-zone=+08:00
innodb_buffer_pool_size=512M
innodb_redo_log_capacity=256M
max_connections=50
local_infile=OFF
secure_file_priv=NULL
general_log=OFF
log-error=C:/BusMind/logs/mysql-error.log
"@
$iniPath = "$base\my.ini"
[IO.File]::WriteAllText($iniPath,$ini,[Text.Encoding]::ASCII)
$p = Start-Process -FilePath $server -ArgumentList "--defaults-file=$iniPath",'--validate-config' -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput "$stage\logs\validate.out" -RedirectStandardError "$stage\logs\validate.err"
if ($p.ExitCode -ne 0) { throw 'MySQL configuration validation failed; inspect protected server logs' }
$p = Start-Process -FilePath $server -ArgumentList "--defaults-file=$iniPath",'--initialize-insecure','--console' -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput "$stage\logs\initialize.out" -RedirectStandardError "$stage\logs\initialize.err"
if ($p.ExitCode -ne 0) { throw 'MySQL data initialization failed; do not delete data directory' }
$p = Start-Process -FilePath $server -ArgumentList '--install','BusMindMySQL',"--defaults-file=$iniPath" -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput "$stage\logs\service.out" -RedirectStandardError "$stage\logs\service.err"
if ($p.ExitCode -ne 0) { throw 'MySQL service registration failed' }
Set-Service -Name BusMindMySQL -StartupType Automatic
Start-Service -Name BusMindMySQL
(Get-Service BusMindMySQL).WaitForStatus('Running',[TimeSpan]::FromSeconds(40))
$initial = "$stage\secrets\initial-root.cnf"
[IO.File]::WriteAllText($initial,"[client]`nuser=root`nhost=127.0.0.1`nport=3306`nprotocol=TCP`n",[Text.Encoding]::ASCII)
$ready = $false
for ($attempt=0; $attempt -lt 20; $attempt++) {
    try { $null = Invoke-BusMindMysql -OptionsPath $initial -Query 'SELECT 1;'; $ready=$true; break } catch { Start-Sleep -Seconds 1 }
}
if (-not $ready) { throw 'New MySQL service not ready for local bootstrap' }
$bytes = New-Object byte[] 32
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$rootPassword = [BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant()
Add-Type -AssemblyName System.Security
$cipher = [Security.Cryptography.ProtectedData]::Protect([Text.Encoding]::ASCII.GetBytes($rootPassword),$null,[Security.Cryptography.DataProtectionScope]::LocalMachine)
[IO.File]::WriteAllText("$stage\secrets\root-password.dpapi",[Convert]::ToBase64String($cipher),[Text.Encoding]::ASCII)
$bootstrap = @"
ALTER USER 'root'@'localhost' IDENTIFIED BY '$rootPassword';
CREATE DATABASE busmind CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'busmind_app'@'127.0.0.1' IDENTIFIED BY '$($app.password)';
GRANT SELECT, INSERT, UPDATE, DELETE ON busmind.* TO 'busmind_app'@'127.0.0.1';
"@
$bootstrapPath = "$stage\secrets\bootstrap.sql"
[IO.File]::WriteAllText($bootstrapPath,$bootstrap,[Text.Encoding]::ASCII)
$null = Invoke-BusMindMysql -OptionsPath $initial -SqlFile $bootstrapPath
$rootOptions = Write-BusMindRootOptions
try {
    $null = Invoke-BusMindMysql -OptionsPath $rootOptions -SqlFile "$stage\init_busmind.sql"
    $result = Invoke-BusMindMysql -OptionsPath $rootOptions -Query "SELECT VERSION() AS version, @@server_uuid AS server_uuid, @@hostname AS hostname, @@port AS port; SELECT COUNT(*) AS objects_created FROM information_schema.tables WHERE table_schema='busmind'; SHOW GRANTS FOR 'busmind_app'@'127.0.0.1';"
    Write-Output $result
} finally { Remove-BusMindRootOptions }
foreach ($temporary in @($initial,$bootstrapPath,"$stage\secrets\app.json")) {
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force }
}
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort 3306 | Select-Object LocalAddress,LocalPort)
if ($listeners | Where-Object { $_.LocalAddress -ne '127.0.0.1' }) { throw 'Unexpected public MySQL listener' }
$listeners | ConvertTo-Json
Write-Output 'MYSQL_SCHEMA_AND_RESTRICTED_APP_READY'
