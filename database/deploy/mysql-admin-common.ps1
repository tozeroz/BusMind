$ErrorActionPreference = 'Stop'
$script:BusMindStage = 'C:\BusMindRecovery'
$script:BusMindMysql = 'C:\BusMind\mysql-8.4.13.1-winx64\bin\mysql.exe'
function Invoke-BusMindMysql {
    param([string]$OptionsPath, [string]$SqlFile, [string]$Query, [string]$Database)
    $psi = New-Object Diagnostics.ProcessStartInfo
    $psi.FileName = $script:BusMindMysql
    $psi.Arguments = "--defaults-extra-file=$OptionsPath --batch --raw --default-character-set=utf8mb4 --connect-timeout=5"
    if ($Database) {
        if ($Database -notmatch '^[a-z0-9_]+$') { throw 'Unexpected database name' }
        $psi.Arguments += " --database=$Database"
    }
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $process = New-Object Diagnostics.Process
    $process.StartInfo = $psi
    [void]$process.Start()
    if ($SqlFile) { $process.StandardInput.WriteLine('source ' + $SqlFile.Replace('\','/')) }
    if ($Query) { $process.StandardInput.WriteLine($Query) }
    $process.StandardInput.Close()
    $out = $process.StandardOutput.ReadToEnd()
    $err = $process.StandardError.ReadToEnd()
    $process.WaitForExit()
    if ($process.ExitCode -ne 0 -or $err -match '(?m)^ERROR ') {
        [IO.File]::WriteAllText("$script:BusMindStage\secrets\last-mysql-error.txt",$err)
        throw "MySQL command failed; protected diagnostic retained; exit=$($process.ExitCode)"
    }
    return $out
}
function Write-BusMindRootOptions {
    Add-Type -AssemblyName System.Security
    $cipher = [Convert]::FromBase64String([IO.File]::ReadAllText("$script:BusMindStage\secrets\root-password.dpapi"))
    $bytes = [Security.Cryptography.ProtectedData]::Unprotect($cipher,$null,[Security.Cryptography.DataProtectionScope]::LocalMachine)
    $password = [Text.Encoding]::ASCII.GetString($bytes)
    $path = "$script:BusMindStage\secrets\root.cnf"
    $text = "[client]`nuser=root`npassword=$password`nhost=127.0.0.1`nport=3306`nprotocol=TCP`n"
    [IO.File]::WriteAllText($path,$text,[Text.Encoding]::ASCII)
    return $path
}
function Remove-BusMindRootOptions {
    $path = "$script:BusMindStage\secrets\root.cnf"
    if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
}
