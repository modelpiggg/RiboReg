[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifest = Join-Path $root 'runtime-data\local\services.json'
if (-not (Test-Path -LiteralPath $manifest)) { Write-Output '没有本项目 start.ps1 生成的服务清单；未停止任何进程。'; exit 0 }

$manifestJson = Get-Content -LiteralPath $manifest -Raw
$state = $manifestJson | ConvertFrom-Json
$startTimeMatches = [regex]::Matches($manifestJson, '"startTimeUtc"\s*:\s*"([^"]+)"')
if ($startTimeMatches.Count -ne @($state.processes).Count) { throw 'Service manifest start-time fields are incomplete; no process was stopped.' }
$unsafe = $false
$entryIndex = 0
foreach ($entry in $state.processes) {
    $expectedTime = [DateTimeOffset]::Parse($startTimeMatches[$entryIndex].Groups[1].Value).UtcDateTime
    $entryIndex++
    $process = Get-Process -Id ([int]$entry.processId) -ErrorAction SilentlyContinue
    if (-not $process) { Write-Output "服务已退出：$($entry.role) PID $($entry.processId)"; continue }
    if ([string]::IsNullOrWhiteSpace([string]$entry.executablePath) -or [string]::IsNullOrWhiteSpace([string]$entry.commandMatch)) {
        Write-Warning "服务清单缺少 $($entry.role) 的可执行文件路径或命令标识；为安全起见未停止 PID $($entry.processId)。"
        $unsafe = $true
        continue
    }
    $cim = $null
    try { $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$entry.processId)" -ErrorAction Stop } catch { }
    if (-not $cim) {
        Write-Warning "无法读取 $($entry.role) PID $($entry.processId) 的命令行；为安全起见未停止。"
        $unsafe = $true
        continue
    }
    $actualTime = $process.StartTime.ToUniversalTime()
    $pathMatches = $process.Path -eq $entry.executablePath
    $commandMatches = $cim.CommandLine -like "*$($entry.commandMatch)*"
    if ($process.ProcessName -ne $entry.processName -or -not $pathMatches -or -not $commandMatches -or
        [Math]::Abs(($actualTime - $expectedTime).TotalSeconds) -gt 3) {
        Write-Warning "PID $($entry.processId) 与本项目记录不完全匹配；为安全起见未停止。"
        $unsafe = $true
        continue
    }
    $taskkill = Join-Path $env:SystemRoot 'System32\taskkill.exe'
    & $taskkill /PID ([string]$process.Id) /T /F | Out-Null
    if ($LASTEXITCODE -ne 0) {
        if (Get-Process -Id $process.Id -ErrorAction SilentlyContinue) { throw "taskkill failed for verified project PID $($process.Id) (exit $LASTEXITCODE)." }
        Write-Output "本项目 $($entry.role) PID $($entry.processId) 在清理期间已自行退出。"
    }
    Write-Output "已停止本项目 $($entry.role) PID $($entry.processId)"
}
if ($unsafe) { throw "存在未能安全识别的进程，保留清单供人工检查：$manifest" }
Remove-Item -LiteralPath $manifest -Force
