[CmdletBinding()]
param(
    [int]$ApiPort = 0,
    [int]$WebPort = 0,
    [int]$StartupTimeoutSeconds = 240,
    [string]$DatabasePath
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $root 'runtime-data\local'
$database = if ($DatabasePath) { $DatabasePath } elseif ($env:RIBOREG_DATABASE_PATH) { $env:RIBOREG_DATABASE_PATH } else { Join-Path $runtime 'riboreg.sqlite3' }
$database = [IO.Path]::GetFullPath($database)
$manifest = Join-Path $runtime 'services.json'
$logs = Join-Path $runtime 'logs'
$ApiPort = if ($ApiPort -gt 0) { $ApiPort } elseif ($env:RIBOREG_API_PORT) { [int]$env:RIBOREG_API_PORT } else { 8000 }
$WebPort = if ($WebPort -gt 0) { $WebPort } elseif ($env:RIBOREG_WEB_PORT) { [int]$env:RIBOREG_WEB_PORT } else { 5173 }
if ($ApiPort -lt 1 -or $ApiPort -gt 65535 -or $WebPort -lt 1 -or $WebPort -gt 65535) { throw 'API and Web ports must be between 1 and 65535.' }
if ($ApiPort -eq $WebPort) { throw 'API and Web ports must be different.' }
if ($StartupTimeoutSeconds -lt 1 -or $StartupTimeoutSeconds -gt 300) { throw 'StartupTimeoutSeconds must be between 1 and 300.' }

$oldDatabasePath = $env:RIBOREG_DATABASE_PATH
$oldApiTarget = $env:RIBOREG_API_TARGET
$oldApiPort = $env:RIBOREG_API_PORT
$oldWebPort = $env:RIBOREG_WEB_PORT
$started = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()

function Assert-PortFree([int]$Port) {
    $tcp = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $Port)
    try { $tcp.Start() }
    catch {
        $owner = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1
        $ownerText = if ($owner) { " PID $($owner.OwningProcess)" } else { '' }
        throw "端口 $Port 已被占用$ownerText；未停止任何进程。请通过 -ApiPort/-WebPort 或 RIBOREG_API_PORT/RIBOREG_WEB_PORT 指定空闲端口。"
    }
    finally { $tcp.Stop() }
}

function Wait-HttpReady([string]$Name, [string]$Url, [System.Diagnostics.Process]$Process, [DateTime]$Deadline) {
    $lastStatus = '<none>'
    $lastError = 'no request attempted'
    $handler = [System.Net.Http.HttpClientHandler]::new()
    $handler.UseProxy = $false
    $client = [System.Net.Http.HttpClient]::new($handler)
    $client.Timeout = [TimeSpan]::FromSeconds(3)
    try {
        while ([DateTime]::UtcNow -lt $Deadline) {
            $Process.Refresh()
            if ($Process.HasExited) { throw "$Name process exited before ready (PID $($Process.Id), exit code $($Process.ExitCode)); last HTTP=$lastStatus; error=$lastError" }
            $response = $null
            try {
                $response = $client.GetAsync($Url).GetAwaiter().GetResult()
                $lastStatus = [int]$response.StatusCode
                $lastError = if ($response.IsSuccessStatusCode) { $null } else { "HTTP $lastStatus $($response.ReasonPhrase)" }
                if ($response.IsSuccessStatusCode) { return }
            } catch {
                $lastError = "$($_.Exception.GetType().Name): $($_.Exception.Message)"
            } finally { if ($null -ne $response) { $response.Dispose() } }
            Start-Sleep -Milliseconds 500
        }
    } finally { $client.Dispose(); $handler.Dispose() }
    throw "$Name readiness deadline expired for $Url; last HTTP=$lastStatus; error=$lastError"
}

if (Test-Path -LiteralPath $manifest) { throw "发现已有服务清单：$manifest。请先核对并运行 scripts\stop.ps1；不会覆盖清单。" }
if (-not (Test-Path -LiteralPath $database)) { throw "未找到数据库：$database。先运行 scripts\setup.ps1 -DatabasePath <路径>。" }
if (-not (Test-Path -LiteralPath (Join-Path $root 'apps\web\node_modules\vite\bin\vite.js'))) { throw '未找到 Vite 依赖，请先运行 scripts\setup.ps1。' }

$python = if ($env:RIBOREG_PYTHON) { (Resolve-Path -LiteralPath $env:RIBOREG_PYTHON).Path } else { (Get-Command python -ErrorAction Stop).Source }
$node = (Get-Command node -ErrorAction Stop).Source
Assert-PortFree $ApiPort
Assert-PortFree $WebPort
New-Item -ItemType Directory -Force -Path $runtime,$logs | Out-Null

try {
    $env:RIBOREG_DATABASE_PATH = $database
    $env:RIBOREG_API_TARGET = "http://127.0.0.1:$ApiPort"
    $env:RIBOREG_API_PORT = "$ApiPort"
    $env:RIBOREG_WEB_PORT = "$WebPort"
    $api = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn','riboreg_api.main:app','--app-dir','apps/api/src','--host','127.0.0.1','--port',"$ApiPort") -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'api.log') -RedirectStandardError (Join-Path $logs 'api-error.log')
    $started.Add($api)
    $worker = Start-Process -FilePath $python -ArgumentList @('-m','riboreg_worker.main') -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'worker.log') -RedirectStandardError (Join-Path $logs 'worker-error.log')
    $started.Add($worker)
    $web = Start-Process -FilePath $node -ArgumentList @('node_modules/vite/bin/vite.js','--host','127.0.0.1','--port',"$WebPort",'--strictPort') -WorkingDirectory (Join-Path $root 'apps\web') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'web.log') -RedirectStandardError (Join-Path $logs 'web-error.log')
    $started.Add($web)

    $deadline = [DateTime]::UtcNow.AddSeconds($StartupTimeoutSeconds)
    Wait-HttpReady 'API' "http://127.0.0.1:$ApiPort/api/v1/healthz" $api $deadline
    Wait-HttpReady 'Web' "http://127.0.0.1:$WebPort/" $web $deadline
    foreach ($process in $started) { $process.Refresh(); if ($process.HasExited) { throw "启动进程已退出：PID $($process.Id)，退出码 $($process.ExitCode)" } }

    $entries = @(
        @{ role='api'; process=$api; commandMatch="uvicorn riboreg_api.main:app --app-dir apps/api/src --host 127.0.0.1 --port $ApiPort" },
        @{ role='worker'; process=$worker; commandMatch='-m riboreg_worker.main' },
        @{ role='web'; process=$web; commandMatch="vite.js --host 127.0.0.1 --port $WebPort --strictPort" }
    ) | ForEach-Object { @{ role=$_.role; processId=$_.process.Id; processName=$_.process.ProcessName; executablePath=(Get-Process -Id $_.process.Id).Path; startTimeUtc=$_.process.StartTime.ToUniversalTime().ToString('o'); commandMatch=$_.commandMatch } }
    @{ database=$database; apiPort=$ApiPort; webPort=$WebPort; startedAtUtc=[DateTime]::UtcNow.ToString('o'); processes=@($entries) } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $manifest -Encoding UTF8
    Write-Output "RiboReg 已启动：http://127.0.0.1:$WebPort"
    Write-Output "API：http://127.0.0.1:$ApiPort/api/v1/healthz"
    Write-Output "服务进程清单：$manifest；日志目录：$logs"
} catch {
    foreach ($process in $started) {
        try {
            $process.Refresh()
            if (-not $process.HasExited) {
                # These Process handles were returned directly by Start-Process in this invocation.
                # Startup has not accepted work yet, so stop only these roots; no process-name search.
                & (Join-Path $env:SystemRoot 'System32\taskkill.exe') /PID ([string]$process.Id) /T /F | Out-Host
                if ($LASTEXITCODE -ne 0 -and (Get-Process -Id $process.Id -ErrorAction SilentlyContinue)) {
                    throw "taskkill failed for this invocation's PID $($process.Id) (exit $LASTEXITCODE)."
                }
            }
        } catch { Write-Warning "Could not clean this invocation's PID $($process.Id): $($_.Exception.Message)" }
    }
    Write-Warning "启动失败：$($_.Exception.Message)"
    foreach ($name in @('api-error.log','worker-error.log','web-error.log')) { $path=Join-Path $logs $name; if(Test-Path $path) { Write-Output "--- $name ---"; Get-Content -LiteralPath $path -Tail 100 } }
    throw
} finally {
    if ($null -eq $oldDatabasePath) { Remove-Item Env:RIBOREG_DATABASE_PATH -ErrorAction SilentlyContinue } else { $env:RIBOREG_DATABASE_PATH = $oldDatabasePath }
    if ($null -eq $oldApiTarget) { Remove-Item Env:RIBOREG_API_TARGET -ErrorAction SilentlyContinue } else { $env:RIBOREG_API_TARGET = $oldApiTarget }
    if ($null -eq $oldApiPort) { Remove-Item Env:RIBOREG_API_PORT -ErrorAction SilentlyContinue } else { $env:RIBOREG_API_PORT = $oldApiPort }
    if ($null -eq $oldWebPort) { Remove-Item Env:RIBOREG_WEB_PORT -ErrorAction SilentlyContinue } else { $env:RIBOREG_WEB_PORT = $oldWebPort }
}
