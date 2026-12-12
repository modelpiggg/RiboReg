[CmdletBinding()]
param([switch]$SkipBrowserSmoke)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $root 'runtime-data\local'
$manifest = Join-Path $runtime 'services.json'
$oldDatabasePath = $env:RIBOREG_DATABASE_PATH
$oldApiTarget = $env:RIBOREG_API_TARGET
$oldWebUrl = $env:RIBOREG_WEB_URL
$python = if ($env:RIBOREG_PYTHON) { (Resolve-Path -LiteralPath $env:RIBOREG_PYTHON).Path } else { (Get-Command python -ErrorAction Stop).Source }

function Get-LocalHttpResponse([string]$Url) {
    $handler = [System.Net.Http.HttpClientHandler]::new()
    $handler.UseProxy = $false
    $client = [System.Net.Http.HttpClient]::new($handler)
    $client.Timeout = [TimeSpan]::FromSeconds(5)
    try {
        $response = $client.GetAsync($Url).GetAwaiter().GetResult()
        try {
            $body = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
            return @{ StatusCode = [int]$response.StatusCode; Body = $body }
        } finally { $response.Dispose() }
    } finally { $client.Dispose(); $handler.Dispose() }
}

try {
    if (-not (Test-Path -LiteralPath $manifest)) { throw '服务清单不存在；请先运行 scripts\start.ps1。' }
    $manifestJson = Get-Content -LiteralPath $manifest -Raw
    $state = $manifestJson | ConvertFrom-Json
    $startTimeMatches = [regex]::Matches($manifestJson, '"startTimeUtc"\s*:\s*"([^"]+)"')
    if ($startTimeMatches.Count -ne @($state.processes).Count) { throw '服务清单启动时间字段不完整。' }
    $database = [IO.Path]::GetFullPath([string]$state.database)
    $apiPort = [int]$state.apiPort
    $webPort = [int]$state.webPort
    if ($apiPort -lt 1 -or $webPort -lt 1 -or $apiPort -eq $webPort) { throw '服务清单中的 API/Web 端口无效。' }
    $env:RIBOREG_DATABASE_PATH = $database
    $env:RIBOREG_API_TARGET = "http://127.0.0.1:$apiPort"
    $env:RIBOREG_WEB_URL = "http://127.0.0.1:$webPort"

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

    $health = Get-LocalHttpResponse "http://127.0.0.1:$apiPort/api/v1/healthz"
    if ($health.StatusCode -ne 200 -or (ConvertFrom-Json $health.Body).status -ne 'ok') { throw "API 健康检查失败：HTTP $($health.StatusCode)" }
    $web = Get-LocalHttpResponse "http://127.0.0.1:$webPort/"
    if ($web.StatusCode -ne 200) { throw "Web 健康检查失败：HTTP $($web.StatusCode)" }
    $entryIndex = 0
    foreach ($entry in $state.processes) {
        $process = Get-Process -Id ([int]$entry.processId) -ErrorAction SilentlyContinue
        if (-not $process) { throw "$($entry.role) 进程 PID $($entry.processId) 不在运行。" }
        $cim = $null
        try { $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$entry.processId)" -ErrorAction Stop } catch { }
        if ([string]::IsNullOrWhiteSpace([string]$entry.executablePath) -or
            [string]::IsNullOrWhiteSpace([string]$entry.commandMatch) -or -not $cim) {
            throw "$($entry.role) PID $($entry.processId) 缺少可验证的进程身份信息；验证失败。"
        }
        $pathMatches = $process.Path -eq $entry.executablePath
        $commandMatches = $cim.CommandLine -like "*$($entry.commandMatch)*"
        if ($process.ProcessName -ne $entry.processName -or -not $pathMatches -or -not $commandMatches) {
            throw "$($entry.role) PID $($entry.processId) 与本项目启动清单不匹配。"
        }
        $expected = [DateTimeOffset]::Parse($startTimeMatches[$entryIndex].Groups[1].Value).UtcDateTime
        $entryIndex++
        if ([Math]::Abs(($process.StartTime.ToUniversalTime() - $expected).TotalSeconds) -gt 3) { throw "$($entry.role) PID $($entry.processId) 启动时间与清单不匹配。" }
    }
    if (-not $SkipBrowserSmoke) {
        Push-Location (Join-Path $root 'apps\web')
        try { & pnpm --filter @riboreg/web exec node '..\..\tests\e2e\rna-stats-smoke.mjs'; if ($LASTEXITCODE -ne 0) { throw '浏览器序列统计 smoke 失败。' } }
        finally { Pop-Location }
    }
    Write-Output "SQLite version: $($dbState[0]); integrity_check=ok; foreign_key_check=0"
    Write-Output "API 127.0.0.1:$apiPort、Worker PID、Web 127.0.0.1:$webPort 以及所选 smoke 检查通过。"
} finally {
    if ($null -eq $oldDatabasePath) { Remove-Item Env:RIBOREG_DATABASE_PATH -ErrorAction SilentlyContinue } else { $env:RIBOREG_DATABASE_PATH = $oldDatabasePath }
    if ($null -eq $oldApiTarget) { Remove-Item Env:RIBOREG_API_TARGET -ErrorAction SilentlyContinue } else { $env:RIBOREG_API_TARGET = $oldApiTarget }
    if ($null -eq $oldWebUrl) { Remove-Item Env:RIBOREG_WEB_URL -ErrorAction SilentlyContinue } else { $env:RIBOREG_WEB_URL = $oldWebUrl }
}
