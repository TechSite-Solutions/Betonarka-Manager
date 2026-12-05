[CmdletBinding()]
param(
    [ValidateSet('Backup', 'Initialize', 'Verify')]
    [string]$Mode = 'Backup',
    [string]$Archive
)

$ErrorActionPreference = 'Stop'
$distro = 'Betonarka-Manager-Docker'
$wsl = Join-Path $env:SystemRoot 'System32\wsl.exe'
$root = Join-Path $env:LOCALAPPDATA 'Betonarka-Manager'
$destination = Join-Path $root 'Backups'
$recovery = Join-Path $root 'Recovery'
$protectedKey = Join-Path $recovery 'identity.dpapi'
$recipientFile = Join-Path $recovery 'recipient.txt'

function ConvertTo-LinuxPath([string]$WindowsPath) {
    $linuxPath = & $wsl -d $distro -u root --cd / --exec wslpath -u $WindowsPath
    if ($LASTEXITCODE -ne 0 -or -not $linuxPath) {
        throw 'The Windows path could not be resolved inside WSL.'
    }
    return $linuxPath
}

function Read-RecoveryIdentity {
    Add-Type -AssemblyName System.Security
    $bytes = [IO.File]::ReadAllBytes($protectedKey)
    $identity = [Security.Cryptography.ProtectedData]::Unprotect(
        $bytes, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser
    )
    try {
        return [Text.Encoding]::ASCII.GetString($identity).Trim()
    } finally {
        [Array]::Clear($identity, 0, $identity.Length)
    }
}

if ($Mode -eq 'Initialize') {
    New-Item -ItemType Directory -Force -Path $destination, $recovery | Out-Null
    if (-not (Test-Path -LiteralPath $protectedKey -PathType Leaf)) {
        $priorArchive = Get-ChildItem -LiteralPath $destination -Filter '*.dump.age' -File | Select-Object -First 1
        if ((Test-Path -LiteralPath $recipientFile) -or $priorArchive) {
            throw 'The original recovery identity is required for the existing backups.'
        }
        Add-Type -AssemblyName System.Security
        $lines = @(& $wsl -d $distro -u root --cd / --exec bash -c 'age-keygen 2>/dev/null')
        $keygenExit = $LASTEXITCODE
        $identity = $lines | Where-Object { $_ -cmatch '^AGE-SECRET-KEY-1[A-Z0-9]+$' }
        if ($keygenExit -ne 0 -or @($identity).Count -ne 1) {
            throw 'The recovery identity could not be generated.'
        }
        $bytes = [Text.Encoding]::ASCII.GetBytes($identity)
        try {
            $encrypted = [Security.Cryptography.ProtectedData]::Protect(
                $bytes, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser
            )
            $file = [IO.File]::Open($protectedKey, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
            try {
                $file.Write($encrypted, 0, $encrypted.Length)
            } finally {
                $file.Dispose()
            }
        } finally {
            [Array]::Clear($bytes, 0, $bytes.Length)
            Remove-Variable lines, identity -ErrorAction SilentlyContinue
        }
    }
    $recipient = Read-RecoveryIdentity | & $wsl -d $distro -u root --cd / --exec age-keygen -y
    if ($LASTEXITCODE -ne 0 -or $recipient -notmatch '^age1[a-z0-9]+$') {
        throw 'The recovery recipient could not be verified.'
    }
    [IO.File]::WriteAllText($recipientFile, $recipient, [Text.Encoding]::ASCII)
    Write-Output 'Backup encryption is initialized for this Windows account.'
    return
}

$helper = ConvertTo-LinuxPath (Join-Path $PSScriptRoot 'backup-erp-wsl.sh')
if ($Mode -eq 'Verify') {
    if (-not $Archive) {
        throw 'Specify an encrypted archive with -Archive.'
    }
    $source = (Resolve-Path -LiteralPath $Archive).ProviderPath
    $sourceInWsl = ConvertTo-LinuxPath $source
    Read-RecoveryIdentity | & $wsl -d $distro -u root --cd / --exec bash $helper verify $sourceInWsl
    if ($LASTEXITCODE -ne 0) { throw 'Restoring the archive to the temporary database failed.' }
    return
}

$recipient = [IO.File]::ReadAllText($recipientFile).Trim()
if ($recipient -notmatch '^age1[a-z0-9]+$') { throw 'Initialize the backup encryption first.' }
$destinationInWsl = ConvertTo-LinuxPath $destination
$name = & $wsl -d $distro -u root --cd / --exec bash $helper backup $destinationInWsl $recipient
if ($LASTEXITCODE -ne 0 -or $name -notmatch '^betonarka-\d{8}T\d{6}Z\.[A-Za-z0-9]{6}\.dump\.age$') {
    throw 'The encrypted backup could not be created.'
}
Write-Output (Join-Path $destination $name)
