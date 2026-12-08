$ErrorActionPreference = 'Stop'

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$logRoot = Join-Path $env:RUNNER_TEMP 'riboreg-ci-services'
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null

$serviceProcesses = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()
$services = @{}
$testFailures = [System.Collections.Generic.List[string]]::new()
$smokeResults = [System.Collections.Generic.List[object]]::new()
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
    param([Parameter(Mandatory)] [string] $Uri)

    try {
        $response = Invoke-WebRequest -Uri $Uri -TimeoutSec 3
        return $response.StatusCode -eq 200
    } catch {
        return $false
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
    $occupied = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalPort -in @(8000, 5173) }
    if ($occupied) {
        $listeners = $occupied | ForEach-Object { "port $($_.LocalPort), PID $($_.OwningProcess)" }
        throw "CI smoke-test ports are already occupied: $($listeners -join '; ')"
    }

    Start-CiService -Name 'api' -FilePath 'python' -ArgumentList @(
        '-m', 'uvicorn', 'riboreg_api.main:app', '--app-dir', 'apps/api/src',
        '--host', '127.0.0.1', '--port', '8000'
    ) -WorkingDirectory $repoRoot
    Start-CiService -Name 'worker' -FilePath 'python' -ArgumentList @(
        '-m', 'riboreg_worker.main'
    ) -WorkingDirectory $repoRoot
    Start-CiService -Name 'web' -FilePath 'node' -ArgumentList @(
        'node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', '5173', '--strictPort'
    ) -WorkingDirectory (Join-Path $repoRoot 'apps/web')

    $apiUri = 'http://127.0.0.1:8000/openapi.json'
    $webUri = $env:RIBOREG_WEB_URL
    $deadline = [DateTime]::UtcNow.AddSeconds(60)
    $ready = $false
    while ([DateTime]::UtcNow -lt $deadline) {
        foreach ($name in @('api', 'worker', 'web')) { Assert-CiServiceRunning -Name $name }
        if ((Test-HttpReady -Uri $apiUri) -and (Test-HttpReady -Uri $webUri)) {
            $ready = $true
            break
        }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) { throw 'API and Web did not both return HTTP 200 before the readiness deadline.' }

    # Recheck process liveness and both endpoints immediately before browser launch.
    foreach ($name in @('api', 'worker', 'web')) { Assert-CiServiceRunning -Name $name }
    if (-not (Test-HttpReady -Uri $apiUri)) { throw "API readiness check failed immediately before Playwright: $apiUri" }
    if (-not (Test-HttpReady -Uri $webUri)) { throw "Web readiness check failed immediately before Playwright: $webUri" }

    Write-Host 'Worker process is alive. Inspecting startup logs before browser test.'
    Write-CiServiceLogs

    $env:RIBOREG_E2E_ARTIFACT_DIR = $logRoot
    $smokeTests = @(
        @{ Name = 'RNA statistics regression smoke'; Script = '../../tests/e2e/rna-stats-smoke.mjs' },
        @{ Name = 'Seven-module comprehensive smoke'; Script = '../../tests/e2e/seven-module-smoke.mjs' }
    )
    foreach ($smoke in $smokeTests) {
        Write-Host "Starting $($smoke.Name)."
        & pnpm --filter @riboreg/web exec node $smoke.Script
        $playwrightExitCode = $LASTEXITCODE
        $smokeResults.Add([ordered]@{
            name = $smoke.Name
            script = $smoke.Script
            exit_code = $playwrightExitCode
            status = if ($null -eq $playwrightExitCode -or $playwrightExitCode -ne 0) { 'FAILED' } else { 'PASSED' }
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
        if (-not (Test-HttpReady -Uri $apiUri)) { $testFailures.Add("API did not respond after $($smoke.Name): $apiUri"); throw $testFailures[-1] }
        if (-not (Test-HttpReady -Uri $webUri)) { $testFailures.Add("Web did not respond after $($smoke.Name): $webUri"); throw $testFailures[-1] }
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
    $suiteStatus = if ($scriptFailed -or $testFailures.Count -gt 0) { 'FAILED' } else { 'PASSED' }
    [ordered]@{
        suite_status = $suiteStatus
        smoke_tests = @($smokeResults)
        setup_or_suite_error = $scriptFailure
    } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $logRoot 'smoke-suite-results.json') -Encoding utf8
    if ($scriptFailed) {
        Write-Host 'Collecting final service logs after failed startup/readiness/browser smoke test.'
        Write-CiServiceLogs
    }
    foreach ($process in $serviceProcesses) {
        try {
            $process.Refresh()
            if (-not $process.HasExited) {
                Write-Host "Stopping CI-owned process PID $($process.Id)."
                Stop-Process -Id $process.Id -Force -ErrorAction Stop
                Wait-Process -Id $process.Id -Timeout 10 -ErrorAction SilentlyContinue
            }
        } catch {
            Write-Warning "Could not stop CI-owned process PID $($process.Id): $_"
        }
    }
    Pop-Location
}
