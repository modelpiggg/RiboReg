[CmdletBinding()]
param([switch]$SkipBrowserSmoke)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $root 'runtime-data\local'
$database = Join-Path $runtime 'riboreg.sqlite3'
$manifest = Join-Path $runtime 'services.json'
$oldDatabasePath = $env:RIBOREG_DATABASE_PATH
$python = if ($env:RIBOREG_PYTHON) { $env:RIBOREG_PYTHON } else { (Get-Command python -ErrorAction Stop).Source }

try {
    if (-not (Test-Path -LiteralPath $manifest)) { throw '服务清单不存在；请先运行 scripts\start.ps1。' }
    $state = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
    if ([IO.Path]::GetFullPath($state.database) -ne [IO.Path]::GetFullPath($database)) { throw '服务清单数据库路径与本地运行目录不一致。' }
    $env:RIBOREG_DATABASE_PATH = $database
    & $python -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Python 依赖检查失败。' }
    $dbState = @'
import os, sqlite3
from pathlib import Path
uri = Path(os.environ['RIBOREG_DATABASE_PATH']).resolve().as_uri() + '?mode=ro'
connection = sqlite3.connect(uri, uri=True)
print(connection.execute('select version_num from alembic_version').fetchone()[0])
print(connection.execute('pragma integrity_check').fetchone()[0])
print(len(connection.execute('pragma foreign_key_check').fetchall()))
'@ | & $python -
    if ($LASTEXITCODE -ne 0 -or $dbState.Count -lt 3 -or $dbState[1] -ne 'ok' -or $dbState[2] -ne '0') { throw "SQLite 版本或完整性检查失败：$($dbState -join '; ')" }
    $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/healthz' -TimeoutSec 5
    if ($health.status -ne 'ok') { throw 'API 健康检查未通过。' }
    Invoke-WebRequest -Uri 'http://127.0.0.1:5173/' -TimeoutSec 5 | Out-Null
    foreach ($entry in $state.processes) {
        $process = Get-Process -Id ([int]$entry.processId) -ErrorAction SilentlyContinue
        if (-not $process) { throw "$($entry.role) 进程不在运行。" }
    }
    if (-not $SkipBrowserSmoke) {
        Push-Location (Join-Path $root 'apps\web')
        try { & node '..\..\tests\e2e\rna-stats-smoke.mjs'; if ($LASTEXITCODE -ne 0) { throw '浏览器序列统计 smoke 失败。' } }
        finally { Pop-Location }
    }
    Write-Output "SQLite version: $($dbState[0]); integrity_check=ok; foreign_key_check=0"
    Write-Output 'API、Worker PID、Web 以及所选 smoke 检查通过。'
} finally {
    if ($null -eq $oldDatabasePath) { Remove-Item Env:RIBOREG_DATABASE_PATH -ErrorAction SilentlyContinue }
    else { $env:RIBOREG_DATABASE_PATH = $oldDatabasePath }
}
