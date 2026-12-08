[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $root 'runtime-data\local'
$database = Join-Path $runtime 'riboreg.sqlite3'
$manifest = Join-Path $runtime 'services.json'
$logs = Join-Path $runtime 'logs'
$oldDatabasePath = $env:RIBOREG_DATABASE_PATH
$started = @()

function Test-PortFree([int]$Port) {
    $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($listener) { throw "端口 $Port 已被进程 $($listener.OwningProcess) 占用；未停止或覆盖该服务。" }
}
function Wait-Http([string]$Url, [System.Diagnostics.Process]$Process) {
    for ($i = 0; $i -lt 30; $i++) {
        if ($Process.HasExited) { throw "服务进程 $($Process.Id) 已退出。" }
        try { Invoke-WebRequest -Uri $Url -TimeoutSec 2 | Out-Null; return } catch { Start-Sleep -Milliseconds 500 }
    }
    throw "服务未就绪：$Url"
}

if (Test-Path -LiteralPath $manifest) { throw "发现已有服务清单：$manifest。请先检查并运行 scripts\stop.ps1；不会覆盖清单。" }
if (-not (Test-Path -LiteralPath $database)) { throw "未找到本地数据库：$database。先运行 scripts\setup.ps1。" }
if (-not (Test-Path -LiteralPath (Join-Path $root 'apps\web\node_modules\vite\bin\vite.js'))) { throw '未找到 Vite 依赖，请先运行 scripts\setup.ps1。' }

$python = if ($env:RIBOREG_PYTHON) { $env:RIBOREG_PYTHON } else { (Get-Command python -ErrorAction Stop).Source }
$node = (Get-Command node -ErrorAction Stop).Source
Test-PortFree 8000
Test-PortFree 5173
New-Item -ItemType Directory -Force -Path $logs | Out-Null

try {
    $env:RIBOREG_DATABASE_PATH = $database
    $api = Start-Process -FilePath $python -ArgumentList '-m uvicorn riboreg_api.main:app --app-dir apps/api/src --host 127.0.0.1 --port 8000' -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'api.log') -RedirectStandardError (Join-Path $logs 'api-error.log')
    $started += $api
    $worker = Start-Process -FilePath $python -ArgumentList '-m riboreg_worker.main' -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'worker.log') -RedirectStandardError (Join-Path $logs 'worker-error.log')
    $started += $worker
    $web = Start-Process -FilePath $node -ArgumentList 'node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173' -WorkingDirectory (Join-Path $root 'apps\web') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'web.log') -RedirectStandardError (Join-Path $logs 'web-error.log')
    $started += $web
    Wait-Http 'http://127.0.0.1:8000/api/v1/healthz' $api
    Wait-Http 'http://127.0.0.1:5173/' $web
    foreach ($process in $started) { $process.Refresh(); if ($process.HasExited) { throw "启动服务已退出：PID $($process.Id)" } }

    $entries = foreach ($item in @(
        @{ role='api'; process=$api; match='uvicorn riboreg_api.main:app' },
        @{ role='worker'; process=$worker; match='-m riboreg_worker.main' },
        @{ role='web'; process=$web; match='vite.js --host 127.0.0.1 --port 5173' }
    )) {
        @{ role=$item.role; processId=$item.process.Id; processName=$item.process.ProcessName; startTimeUtc=$item.process.StartTime.ToUniversalTime().ToString('o'); commandMatch=$item.match }
    }
    @{ database=$database; startedAtUtc=[DateTime]::UtcNow.ToString('o'); processes=@($entries) } |
        ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $manifest -Encoding UTF8
    Write-Output 'RiboReg 已启动： http://127.0.0.1:5173'
    Write-Output "服务进程清单：$manifest"
    Write-Output "日志目录：$logs"
} catch {
    foreach ($process in $started) { if (-not $process.HasExited) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue } }
    throw
} finally {
    if ($null -eq $oldDatabasePath) { Remove-Item Env:RIBOREG_DATABASE_PATH -ErrorAction SilentlyContinue }
    else { $env:RIBOREG_DATABASE_PATH = $oldDatabasePath }
}
