$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$lock = Join-Path $root 'pylock.toml'
$pyproject = Join-Path $root 'pyproject.toml'

# Prefer an explicitly selected project interpreter; otherwise use the active
# environment's Python, then the Windows py launcher for Python 3.11.
$pythonCommand = $env:RIBOREG_PYTHON
$pythonArgs = @()
if (-not $pythonCommand) {
    $pythonOnPath = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonOnPath) {
        $pythonCommand = $pythonOnPath.Source
    } else {
        $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
        if (-not $pyLauncher) { throw 'Python 3.11 was not found. Activate the project environment, set RIBOREG_PYTHON, or install the Python launcher.' }
        $pythonCommand = $pyLauncher.Source
        $pythonArgs = @('-3.11')
    }
}

$version = & $pythonCommand @pythonArgs -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($version.Trim() -ne '3.11') { throw "Python 3.11 is required to generate this lock; selected interpreter is Python $($version.Trim()). Set RIBOREG_PYTHON to a Python 3.11 interpreter." }

# Read runtime, development, and build requirements from the sole source of truth.
$requirements = @(& $pythonCommand @pythonArgs -c "import sys, tomllib; p=tomllib.load(open(sys.argv[1], 'rb')); print('\n'.join(p['project']['dependencies'] + p['project']['optional-dependencies']['dev'] + p['build-system']['requires']))" $pyproject)
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $pythonCommand @pythonArgs -m pip lock --index-url https://pypi.org/simple --output $lock @requirements
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Generated platform-specific Python lock: $lock"
