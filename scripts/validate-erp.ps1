# Run in a clean checkout with Docker Desktop (Linux containers).
# Uses disposable containers and one unique test database volume. No production data.
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$project = "betonarka-ci-" + [Guid]::NewGuid().ToString("N").Substring(0,12)
$composeArgs = @('compose','--project-name',$project,'--env-file','.env.erp.example','-f','docker-compose.ci.yml')
$failed = $false
$locationPushed = $false
$composeStarted = $false

function Invoke-DockerChecked {
    param([string[]]$Arguments)
    & docker @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw ("Docker command failed (exit " + $LASTEXITCODE + "): " + ($Arguments -join ' '))
    }
}

try {
    Push-Location $root
    $locationPushed = $true
    Write-Host "=== Git checkout verification ==="
    $head = & git rev-parse --verify HEAD
    if ($LASTEXITCODE -ne 0 -or -not $head) {
        throw 'Cannot determine Git commit. Run from a clean Git clone.'
    }
    $dirty = & git status --porcelain --untracked-files=normal
    if ($LASTEXITCODE -ne 0) {
        throw 'Cannot verify Git working tree.'
    }
    if ($dirty) {
        throw 'Working tree is not clean. Use a separate clean checkout; do not delete user files.'
    }
    Write-Host "Validated source commit: $head"
    Write-Host "CI project: $project"
    Write-Host "=== Docker engine / Compose ==="
    Invoke-DockerChecked -Arguments @('info','--format','{{.ServerVersion}}')
    Invoke-DockerChecked -Arguments @('compose','version')
    Write-Host "=== Compose validation ==="
    Invoke-DockerChecked -Arguments @('compose','--env-file','.env.erp.example','-f','docker-compose.erp.yml','config','--quiet')
    Invoke-DockerChecked -Arguments ($composeArgs + @('config','--quiet'))
    # Keep independent job results visible even if one of them fails.
    $composeStarted = $true
    $jobs = @('backend','frontend')
    foreach ($job in $jobs) {
        Write-Host "=== $job validation ==="
        try {
            Invoke-DockerChecked -Arguments ($composeArgs + @('run','--rm','-T',$job))
            Write-Host "$job PASSED" -ForegroundColor Green
        }
        catch {
            $failed = $true
            Write-Warning "$job FAILED"
            Write-Warning $_.Exception.Message
        }
    }
}
catch {
    $failed = $true
    Write-Warning $_.Exception.Message
}
finally {
    if ($composeStarted) {
        Write-Host "=== Cleaning only disposable project $project ==="
        try {
            Invoke-DockerChecked -Arguments ($composeArgs + @('down','--volumes','--remove-orphans'))
        }
        catch {
            $failed = $true
            Write-Warning ("Cleanup failed for " + $project + ": " + $_.Exception.Message)
        }
    }
    if ($locationPushed) {
        Pop-Location
    }
}
if ($failed) {
    Write-Host 'ERP VALIDATION FAILED' -ForegroundColor Red
    exit 1
}
Write-Host 'ERP VALIDATION PASSED' -ForegroundColor Green
exit 0
