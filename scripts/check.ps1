$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

# Select the project Python explicitly when needed, but do not depend on a
# developer's machine-specific Conda or npm installation path.
$pythonCommand = if ($env:RIBOREG_PYTHON) { $env:RIBOREG_PYTHON } else { (Get-Command python -ErrorAction SilentlyContinue).Source }
if (-not $pythonCommand -or -not (Test-Path -LiteralPath $pythonCommand)) {
    throw 'Python was not found. Set RIBOREG_PYTHON to the project Python executable.'
}
$pythonVersion = & $pythonCommand -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
if ($LASTEXITCODE -ne 0 -or $pythonVersion -ne '3.11') {
    throw "Python 3.11 is required; selected interpreter reports $pythonVersion. Set RIBOREG_PYTHON to a Python 3.11 executable."
}

$pnpmCommand = if ($env:PNPM_COMMAND) { $env:PNPM_COMMAND } else { (Get-Command pnpm -ErrorAction SilentlyContinue).Source }
if (-not $pnpmCommand -or -not (Test-Path -LiteralPath $pnpmCommand)) {
    throw 'pnpm was not found. Install the project-pinned pnpm version or set PNPM_COMMAND.'
}

$testTemp = Join-Path $root 'runtime-data\pytest-tmp'
New-Item -ItemType Directory -Force -Path $testTemp | Out-Null
& $pythonCommand -m pytest -q --basetemp=$testTemp (Join-Path $root 'tests')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $pythonCommand -m pip check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Push-Location $root
try {
    & $pnpmCommand build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $pnpmCommand test
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}
