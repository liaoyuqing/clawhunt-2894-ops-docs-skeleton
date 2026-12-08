# run_all.ps1 - one click verification for the member space platform ops docs
# Windows PowerShell 5.1 compatible. Pure ASCII on purpose.

param(
    [switch]$SkipInstall,
    [switch]$SkipExport
)

$ErrorActionPreference = 'Stop'

try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }
try { $OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }
$env:PYTHONIOENCODING = 'utf-8'

function Write-Section {
    param([string]$Text)
    Write-Host ''
    Write-Host ('=== ' + $Text + ' ===')
}

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Push-Location $here
$failed = 0
try {
    $checks = Join-Path $here 'docs\checks'
    if (-not (Test-Path -LiteralPath $checks)) {
        New-Item -ItemType Directory -Path $checks | Out-Null
    }

    Write-Section 'environment'
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) {
        Write-Host 'FAIL python not found in PATH'
        exit 2
    }
    python -c "import sys; print('python ' + sys.version.split()[0])"
    if ($LASTEXITCODE -ne 0) { exit 2 }

    Write-Section 'dependencies'
    python -c "import docx, reportlab" 2>$null
    if ($LASTEXITCODE -ne 0) {
        if ($SkipInstall) {
            Write-Host 'FAIL python-docx or reportlab is missing and -SkipInstall was given'
            exit 2
        }
        Write-Host 'installing dependencies from requirements.txt'
        python -m pip install --disable-pip-version-check -r requirements.txt
        if ($LASTEXITCODE -ne 0) {
            Write-Host 'WARN pip install failed, retry with packages already present'
        }
    }
    python -c "import docx, reportlab; print('python-docx and reportlab ready')"
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'FAIL python-docx or reportlab is missing'
        exit 2
    }

    Write-Section 'committed artifacts (read only)'
    python docs\ops\scripts\check_determinism.py --read-only --log docs\checks\committed.log
    if ($LASTEXITCODE -ne 0) { $failed = $failed + 1 }
    python docs\ops\scripts\update_manifest.py --check
    if ($LASTEXITCODE -ne 0) { $failed = $failed + 1 }

    if (-not $SkipExport) {
        Write-Section 'export templates to docx and pdf'
        python docs\ops\scripts\export_all.py --log docs\checks\export.log
        if ($LASTEXITCODE -ne 0) { $failed = $failed + 1 }
    }

    Write-Section 'export determinism'
    python docs\ops\scripts\check_determinism.py --log docs\checks\determinism.log
    if ($LASTEXITCODE -ne 0) { $failed = $failed + 1 }

    Write-Section 'validate structure, naming, templates, dates, hygiene'
    python docs\ops\scripts\validate_ops_docs.py --check-exports --log docs\checks\validate.log
    if ($LASTEXITCODE -ne 0) { $failed = $failed + 1 }

    Write-Section 'negative self test'
    python docs\ops\scripts\selftest_negative.py --log docs\checks\negatives.log
    if ($LASTEXITCODE -ne 0) { $failed = $failed + 1 }

    Write-Section 'result'
    if ($failed -eq 0) {
        Write-Host 'ALL CHECKS PASSED'
    } else {
        Write-Host ('FAILED steps: ' + $failed)
    }
}
finally {
    Pop-Location
}
exit $failed
