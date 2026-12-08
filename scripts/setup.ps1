[CmdletBinding()]
param(
    [switch]$SkipPythonInstall,
    [switch]$SkipWebInstall,
    [switch]$UseExistingDatabase
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $root 'runtime-data\local'
$database = Join-Path $runtime 'riboreg.sqlite3'

function Invoke-Checked([string]$File, [string[]]$Arguments) {
    & $File @Arguments
    if ($LASTEXITCODE -ne 0) { throw "命令失败（退出码 $LASTEXITCODE）：$File $($Arguments -join ' ')" }
}

$python = if ($env:RIBOREG_PYTHON) { $env:RIBOREG_PYTHON } else { (Get-Command python -ErrorAction Stop).Source }
$pythonVersion = (& $python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
if ($LASTEXITCODE -ne 0 -or $pythonVersion -ne '3.11') { throw "需要 Python 3.11；当前解释器：$python ($pythonVersion)。可设置 RIBOREG_PYTHON 指向正确解释器。" }

$node = (Get-Command node -ErrorAction Stop).Source
$nodeVersion = (& $node --version).Trim()
if ($LASTEXITCODE -ne 0 -or $nodeVersion -notmatch '^v26\.') { throw "需要 Node.js 26.x；当前版本：$nodeVersion" }
$pnpmVersion = (& pnpm --version).Trim()
if ($LASTEXITCODE -ne 0 -or $pnpmVersion -ne '12.25.1') { throw "需要 pnpm 12.25.1；当前版本：$pnpmVersion" }

New-Item -ItemType Directory -Force -Path $runtime | Out-Null
if ((Test-Path -LiteralPath $database) -and -not $UseExistingDatabase) {
    throw "本地数据库已存在，未覆盖或自动迁移：$database。检查备份后如确需升级，请显式使用 -UseExistingDatabase。"
}

Push-Location $root
try {
    if (-not $SkipPythonInstall) {
        Invoke-Checked $python @('-m', 'pip', 'install', '-e', '.[dev]')
        Invoke-Checked $python @('-m', 'pip', 'check')
    }
    if (-not $SkipWebInstall) { Invoke-Checked 'pnpm' @('install', '--frozen-lockfile') }
    if (-not (Test-Path -LiteralPath $database)) {
        $env:RIBOREG_DATABASE_PATH = $database
        Invoke-Checked $python @('scripts\database.py', 'upgrade', '--path', $database)
    } elseif ($UseExistingDatabase) {
        Write-Warning '将升级用户明确指定的候选副本本地数据库；请先自行备份。'
        $env:RIBOREG_DATABASE_PATH = $database
        Invoke-Checked $python @('scripts\database.py', 'upgrade', '--path', $database)
    }
    Write-Output "RiboReg 本地数据库准备完成：$database"
} finally {
    Remove-Item Env:RIBOREG_DATABASE_PATH -ErrorAction SilentlyContinue
    Pop-Location
}
