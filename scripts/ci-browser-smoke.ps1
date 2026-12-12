param([switch]$ReportOnly)

$ErrorActionPreference = 'Stop'

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$tempRoot = if ($env:RUNNER_TEMP) { $env:RUNNER_TEMP } elseif ($env:TEMP) { $env:TEMP } else { [IO.Path]::GetTempPath() }
$logBaseRoot = Join-Path $tempRoot 'riboreg-ci-services'
New-Item -ItemType Directory -Force -Path $logBaseRoot | Out-Null
$runId = '{0}-{1}' -f [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ'), [Guid]::NewGuid().ToString('N')
$logRoot = Join-Path $logBaseRoot $runId
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null

# Keep the CI defaults, while allowing local smoke runs to coexist with other
# projects that already own the conventional development ports.
$apiPort = if ($env:RIBOREG_API_PORT) { [int]$env:RIBOREG_API_PORT } else { 8000 }
$webPort = if ($env:RIBOREG_WEB_PORT) { [int]$env:RIBOREG_WEB_PORT } else { 5173 }
$startupTimeoutSeconds = if ($env:RIBOREG_STARTUP_TIMEOUT_SECONDS) { [int]$env:RIBOREG_STARTUP_TIMEOUT_SECONDS } else { 240 }
foreach ($port in @($apiPort, $webPort)) {
    if ($port -lt 1 -or $port -gt 65535) { throw "Invalid CI smoke-test port: $port" }
}
if ($startupTimeoutSeconds -lt 30 -or $startupTimeoutSeconds -gt 600) { throw "Invalid startup timeout: $startupTimeoutSeconds (allowed 30-600 seconds)." }
$apiTarget = if ($env:RIBOREG_API_TARGET) { $env:RIBOREG_API_TARGET } else { "http://127.0.0.1:$apiPort" }
$webUri = if ($env:RIBOREG_WEB_PORT) { "http://127.0.0.1:$webPort" } elseif ($env:RIBOREG_WEB_URL) { $env:RIBOREG_WEB_URL } else { "http://127.0.0.1:$webPort" }
$pythonExecutable = if ($env:RIBOREG_PYTHON) { (Resolve-Path -LiteralPath $env:RIBOREG_PYTHON).Path } else { (Get-Command python -ErrorAction Stop).Source }
$previousApiTarget = $env:RIBOREG_API_TARGET
$previousWebUrl = $env:RIBOREG_WEB_URL
$previousPythonPath = $env:PYTHONPATH
$pythonSourcePaths = @(
    (Join-Path $repoRoot 'apps/api/src'),
    (Join-Path $repoRoot 'apps/worker/src'),
    (Join-Path $repoRoot 'packages/platform-core/src'),
    (Join-Path $repoRoot 'packages/bioengine/src')
)
if ($previousPythonPath) { $pythonSourcePaths += $previousPythonPath }
$env:PYTHONPATH = $pythonSourcePaths -join [System.IO.Path]::PathSeparator
$env:RIBOREG_API_TARGET = $apiTarget
$env:RIBOREG_WEB_URL = $webUri

$serviceProcesses = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()
$services = @{}
$testFailures = [System.Collections.Generic.List[string]]::new()
$smokeResults = [System.Collections.Generic.List[object]]::new()
$readinessDiagnostics = @{
    api = @{ Uri = "http://127.0.0.1:$apiPort/openapi.json"; StatusCode = $null; Error = 'not checked' }
    web = @{ Uri = $webUri; StatusCode = $null; Error = 'not checked' }
}
$scriptFailed = $false
$scriptFailure = $null

function Start-CiService {
    param(
        [Parameter(Mandatory)] [string] $Name,
        [Parameter(Mandatory)] [string] $FilePath,
        [Parameter(Mandatory)] [string[]] $ArgumentList,
        [Parameter(Mandatory)] [string] $WorkingDirectory
    )

    $stdout = Join-Path $logRoot "$Name.stdout.log"
    $stderr = Join-Path $logRoot "$Name.stderr.log"
    $process = Start-Process -FilePath $FilePath -ArgumentList $ArgumentList `
        -WorkingDirectory $WorkingDirectory -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    $serviceProcesses.Add($process)
    $services[$Name] = @{
        Process = $process
        Stdout = $stdout
        Stderr = $stderr
    }
    Write-Host "Started $Name (PID $($process.Id)); logs: $stdout ; $stderr"
}

function Assert-CiServiceRunning {
    param([Parameter(Mandatory)] [string] $Name)

    $process = $services[$Name].Process
    $process.Refresh()
    if ($process.HasExited) {
        throw "$Name exited before Playwright completed (PID $($process.Id), exit code $($process.ExitCode))."
    }
}

function Test-HttpReady {
    param([Parameter(Mandatory)] [ValidateSet('api', 'web')] [string] $Name)

    $uri = $readinessDiagnostics[$Name].Uri
    $handler = [System.Net.Http.HttpClientHandler]::new()
    $handler.UseProxy = $false
    $client = [System.Net.Http.HttpClient]::new($handler)
    $client.Timeout = [TimeSpan]::FromSeconds(3)
    $response = $null
    try {
        $response = $client.GetAsync($uri).GetAwaiter().GetResult()
        $statusCode = [int]$response.StatusCode
        $readinessDiagnostics[$Name] = @{
            Uri = $uri
            StatusCode = $statusCode
            Error = if ($statusCode -eq 200) { $null } else { "HTTP $statusCode $($response.ReasonPhrase)" }
        }
    } catch {
        $exceptionText = $_.Exception.ToString()
        $category = if ($exceptionText -match 'timed out|timeout|TaskCanceledException') {
            'request timeout'
        } elseif ($exceptionText -match 'actively refused|connection refused|ConnectionRefused') {
            'connection refused'
        } else {
            $_.Exception.GetType().FullName
        }
        $readinessDiagnostics[$Name] = @{
            Uri = $uri
            StatusCode = $null
            Error = "$category`: $($_.Exception.Message)"
        }
    } finally {
        if ($null -ne $response) { $response.Dispose() }
        $client.Dispose()
        $handler.Dispose()
    }
    return ($readinessDiagnostics[$Name].StatusCode -eq 200 -and $null -eq $readinessDiagnostics[$Name].Error)
}

function Write-ReadinessDiagnostics {
    foreach ($name in @('api', 'web')) {
        $state = $readinessDiagnostics[$name]
        Write-Host ("{0} readiness: URI={1}; last_status={2}; last_error={3}" -f $name, $state.Uri,
            $(if ($null -eq $state.StatusCode) { '<none>' } else { $state.StatusCode }),
            $(if ($state.Error) { $state.Error } else { '<none>' }))
    }
}

function Write-CiServiceLogs {
    foreach ($name in @('api', 'worker', 'web')) {
        if (-not $services.ContainsKey($name)) { continue }
        foreach ($stream in @('Stdout', 'Stderr')) {
            $path = $services[$name][$stream]
            Write-Host "--- $name $stream ($path) ---"
            if (Test-Path -LiteralPath $path) {
                $log = Get-Content -LiteralPath $path -Tail 200 -ErrorAction SilentlyContinue
                if ($log) { $log } else { Write-Host '<empty>' }
            } else {
                Write-Host '<log file was not created>'
            }
        }
    }
}

Push-Location $repoRoot
try {
    foreach ($port in @($apiPort, $webPort)) {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $port)
        try {
            $listener.Start()
        } catch [System.Net.Sockets.SocketException] {
            throw "CI smoke-test port $port cannot be bound ($($_.Exception.SocketErrorCode)); choose an unused configured port."
        } finally {
            $listener.Stop()
        }
    }

    Start-CiService -Name 'api' -FilePath $pythonExecutable -ArgumentList @(
        '-m', 'uvicorn', 'riboreg_api.main:app', '--app-dir', 'apps/api/src',
        '--host', '127.0.0.1', '--port', "$apiPort"
    ) -WorkingDirectory $repoRoot
    Start-CiService -Name 'worker' -FilePath $pythonExecutable -ArgumentList @(
        '-m', 'riboreg_worker.main'
    ) -WorkingDirectory $repoRoot
    Start-CiService -Name 'web' -FilePath 'node' -ArgumentList @(
        'node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', "$webPort", '--strictPort'
    ) -WorkingDirectory (Join-Path $repoRoot 'apps/web')

    $apiUri = $readinessDiagnostics.api.Uri
    $deadline = [DateTime]::UtcNow.AddSeconds($startupTimeoutSeconds)
    $ready = $false
    while ([DateTime]::UtcNow -lt $deadline) {
        foreach ($name in @('api', 'worker', 'web')) { Assert-CiServiceRunning -Name $name }
        $apiReady = Test-HttpReady -Name api
        $webReady = Test-HttpReady -Name web
        if ($apiReady -and $webReady) {
            $ready = $true
            break
        }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) {
        Write-ReadinessDiagnostics
        throw 'API and Web did not both return HTTP 200 before the readiness deadline.'
    }

    # Recheck process liveness and both endpoints immediately before browser launch.
    foreach ($name in @('api', 'worker', 'web')) { Assert-CiServiceRunning -Name $name }
    if (-not (Test-HttpReady -Name api)) { Write-ReadinessDiagnostics; throw "API readiness check failed immediately before Playwright: $apiUri" }
    if (-not (Test-HttpReady -Name web)) { Write-ReadinessDiagnostics; throw "Web readiness check failed immediately before Playwright: $webUri" }

    Write-Host 'Worker process is alive. Inspecting startup logs before browser test.'
    Write-CiServiceLogs

    $env:RIBOREG_E2E_ARTIFACT_DIR = $logRoot
    $smokeTests = if ($ReportOnly) {
        @(@{
            Name = 'Report module standalone browser smoke'
            Script = '../../tests/e2e/report-module-smoke.mjs'
            LogFile = 'report-module-smoke.log'
            Evidence = @('report-module-smoke.log', 'report-module/report-module-results.json', 'report-module/report-module-failure.png', 'report-module/report-selector-after-refresh.png', 'report-module/report-reopened.png')
        })
    } else { @(
        @{
            Name = 'RNA statistics regression smoke'
            Script = '../../tests/e2e/rna-stats-smoke.mjs'
            LogFile = 'rna-stats-smoke.log'
            Evidence = @('rna-stats-smoke.log', 'rna-stats-results.json', 'rna-stats-failure.png')
        },
        @{
            Name = 'WebGL software rendering probe'
            Script = '../../tests/e2e/webgl-probe.mjs'
            LogFile = 'webgl-probe.log'
            Evidence = @('webgl-probe.log', 'webgl-probe-results.json')
        },
        @{
            Name = 'Seven-module comprehensive smoke'
            Script = '../../tests/e2e/seven-module-smoke.mjs'
            LogFile = 'seven-module-smoke.log'
            Evidence = @('seven-module-smoke.log', 'seven-module-results.json', 'seven-module-failure.png', 'report-selector-diagnostic.png')
        },
        @{
            Name = 'Report module standalone browser smoke'
            Script = '../../tests/e2e/report-module-smoke.mjs'
            LogFile = 'report-module-smoke.log'
            Evidence = @('report-module-smoke.log', 'report-module/report-module-results.json', 'report-module/report-module-failure.png', 'report-module/report-selector-after-refresh.png', 'report-module/report-reopened.png')
        }
    ) }
    foreach ($smoke in $smokeTests) {
        Write-Host "Starting $($smoke.Name)."
        $smokeLog = Join-Path $logRoot $smoke.LogFile
        & pnpm --filter @riboreg/web exec node $smoke.Script 2>&1 | Tee-Object -FilePath $smokeLog | Out-Host
        $playwrightExitCode = $LASTEXITCODE
        $smokeResults.Add([ordered]@{
            name = $smoke.Name
            script = $smoke.Script
            exit_code = $playwrightExitCode
            status = if ($null -eq $playwrightExitCode -or $playwrightExitCode -ne 0) { 'FAILED' } else { 'PASSED' }
            evidence_files = @($smoke.Evidence | Where-Object { Test-Path -LiteralPath (Join-Path $logRoot $_) } | ForEach-Object { $_ })
            missing_evidence_files = @($smoke.Evidence | Where-Object { -not (Test-Path -LiteralPath (Join-Path $logRoot $_)) } | ForEach-Object { $_ })
        })
        if ($null -eq $playwrightExitCode -or $playwrightExitCode -ne 0) {
            $testFailures.Add("$($smoke.Name) failed with exit code $playwrightExitCode")
            Write-Host "FAILED: $($smoke.Name); continuing to collect independent smoke evidence if services remain healthy."
        } else {
            Write-Host "PASSED: $($smoke.Name)"
        }

        foreach ($name in @('api', 'worker', 'web')) {
            try { Assert-CiServiceRunning -Name $name }
            catch {
                $testFailures.Add("$name became unavailable after $($smoke.Name): $_")
                throw
            }
        }
        if (-not (Test-HttpReady -Name api)) { Write-ReadinessDiagnostics; $testFailures.Add("API did not respond after $($smoke.Name): $apiUri"); throw $testFailures[-1] }
        if (-not (Test-HttpReady -Name web)) { Write-ReadinessDiagnostics; $testFailures.Add("Web did not respond after $($smoke.Name): $webUri"); throw $testFailures[-1] }
    }
    if ($testFailures.Count -gt 0) {
        throw "Browser smoke suite failed: $($testFailures -join '; ')"
    }
} catch {
    $scriptFailed = $true
    $scriptFailure = $_.Exception.Message
    Write-Host "CI browser smoke test failed: $_"
    throw
} finally {
    Remove-Item Env:RIBOREG_E2E_ARTIFACT_DIR -ErrorAction SilentlyContinue
    if ($null -eq $previousApiTarget) { Remove-Item Env:RIBOREG_API_TARGET -ErrorAction SilentlyContinue } else { $env:RIBOREG_API_TARGET = $previousApiTarget }
    if ($null -eq $previousWebUrl) { Remove-Item Env:RIBOREG_WEB_URL -ErrorAction SilentlyContinue } else { $env:RIBOREG_WEB_URL = $previousWebUrl }
    if ($null -eq $previousPythonPath) { Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue } else { $env:PYTHONPATH = $previousPythonPath }
    $suiteStatus = if ($scriptFailed -or $testFailures.Count -gt 0) { 'FAILED' } else { 'PASSED' }
    [ordered]@{
        suite_status = $suiteStatus
        smoke_tests = @($smokeResults)
        setup_or_suite_error = $scriptFailure
    } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $logRoot 'smoke-suite-results.json') -Encoding utf8
    if ($scriptFailed) {
        Write-ReadinessDiagnostics
        Write-Host 'Collecting final service logs after failed startup/readiness/browser smoke test.'
        Write-CiServiceLogs
    }
    foreach ($process in $serviceProcesses) {
        try {
            $process.Refresh()
            $current = Get-CimInstance Win32_Process -Filter "ProcessId = $($process.Id)" -ErrorAction SilentlyContinue
            if ($current -and $current.ExecutablePath -eq $process.Path) {
                Write-Host "Stopping CI-owned process tree PID $($process.Id)."
                & (Join-Path $env:SystemRoot 'System32\taskkill.exe') /PID ([string]$process.Id) /T /F | Out-Host
                if ($LASTEXITCODE -ne 0 -and (Get-Process -Id $process.Id -ErrorAction SilentlyContinue)) {
                    throw "taskkill failed for CI-owned PID $($process.Id) (exit $LASTEXITCODE)."
                }
                Wait-Process -Id $process.Id -Timeout 10 -ErrorAction SilentlyContinue
            } elseif ($current) {
                Write-Warning "PID $($process.Id) identity changed; did not stop it."
            }
        } catch {
            Write-Warning "Could not stop CI-owned process PID $($process.Id): $_"
        }
    }
    Pop-Location
}
