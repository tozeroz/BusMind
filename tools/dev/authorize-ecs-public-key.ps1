# Run manually in an elevated PowerShell on the confirmed NEW Windows ECS.
# Public key only. Existing authorized keys are preserved and backed up.
param([Parameter(Mandatory=$true)][string]$PublicKey)
$ErrorActionPreference = 'Stop'
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run in an elevated PowerShell on the NEW ECS.'
}
$os = Get-CimInstance Win32_OperatingSystem
if ($os.Caption -notmatch 'Windows Server') { throw 'Expected Windows Server. Stop and verify target.' }
if ($PublicKey -notmatch '^ssh-ed25519 [A-Za-z0-9+/=]+(?: [^\r\n]*)?$') {
    throw 'Expected one valid ed25519 public-key line.'
}
$sshDir = Join-Path $env:ProgramData 'ssh'
$configPath = Join-Path $sshDir 'sshd_config'
$configText = Get-Content -LiteralPath $configPath -Raw
if ($configText -notmatch '(?im)^\s*Match\s+Group\s+administrators\s*$' -or
    $configText -notmatch '(?im)^\s*AuthorizedKeysFile\s+__PROGRAMDATA__/ssh/administrators_authorized_keys\s*$') {
    throw 'Custom administrator key configuration detected. Ask for inspection before proceeding.'
}
$keyFile = Join-Path $sshDir 'administrators_authorized_keys'
$existing = ''
if (Test-Path -LiteralPath $keyFile) {
    $bytes = [IO.File]::ReadAllBytes($keyFile)
    if ($bytes.Length -ge 2 -and (($bytes[0] -eq 255 -and $bytes[1] -eq 254) -or
        ($bytes[0] -eq 254 -and $bytes[1] -eq 255))) {
        throw 'Existing authorized keys use UTF-16. Stop for an encoding-preserving review.'
    }
    $backup = $keyFile + '.busmind-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.bak'
    Copy-Item -LiteralPath $keyFile -Destination $backup -ErrorAction Stop
    Get-Acl -LiteralPath $keyFile | Export-Clixml -LiteralPath ($backup + '.acl.xml')
    $existing = [IO.File]::ReadAllText($keyFile)
}
$parts = $PublicKey.Trim() -split '\s+'
$body = $parts[0] + ' ' + $parts[1]
if (-not $existing.Contains($body)) {
    $prefix = ''
    if ($existing.Length -gt 0 -and -not $existing.EndsWith("`n")) { $prefix = "`r`n" }
    [IO.File]::AppendAllText($keyFile, $prefix + $PublicKey.Trim() + "`r`n", [Text.Encoding]::ASCII)
}
$admins = New-Object Security.Principal.SecurityIdentifier('S-1-5-32-544')
$system = New-Object Security.Principal.SecurityIdentifier('S-1-5-18')
$acl = New-Object Security.AccessControl.FileSecurity
$acl.SetAccessRuleProtection($true, $false)
$acl.SetOwner($admins)
$acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($admins, 'FullControl', 'Allow')))
$acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($system, 'FullControl', 'Allow')))
Set-Acl -LiteralPath $keyFile -AclObject $acl
if (-not ([IO.File]::ReadAllText($keyFile)).Contains($body)) { throw 'Public key verification failed.' }
Write-Output 'BUSMIND_SSH_KEY_READY'
