[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifest = Join-Path $root 'runtime-data\local\services.json'
if (-not (Test-Path -LiteralPath $manifest)) { Write-Output '没有本项目 start.ps1 生成的服务清单；未停止任何进程。'; exit 0 }

$state = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
$unsafe = $false
foreach ($entry in $state.processes) {
    $process = Get-Process -Id ([int]$entry.processId) -ErrorAction SilentlyContinue
    if (-not $process) { Write-Output "服务已退出：$($entry.role) PID $($entry.processId)"; continue }
    $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$entry.processId)" -ErrorAction SilentlyContinue
    $expectedTime = [DateTime]::Parse($entry.startTimeUtc).ToUniversalTime()
    $actualTime = $process.StartTime.ToUniversalTime()
    if ($process.ProcessName -ne $entry.processName -or -not $cim -or
        $cim.CommandLine -notlike "*$($entry.commandMatch)*" -or
        [Math]::Abs(($actualTime - $expectedTime).TotalSeconds) -gt 3) {
        Write-Warning "PID $($entry.processId) 与本项目记录不完全匹配；为安全起见未停止。"
        $unsafe = $true
        continue
    }
    if ($entry.role -eq 'worker') {
        $all = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
        $ownedIds = [System.Collections.Generic.HashSet[int]]::new()
        [void]$ownedIds.Add([int]$entry.processId)
        do {
            $added = $false
            foreach ($child in $all) {
                if ($ownedIds.Contains([int]$child.ParentProcessId) -and -not $ownedIds.Contains([int]$child.ProcessId)) {
                    [void]$ownedIds.Add([int]$child.ProcessId)
                    $added = $true
                }
            }
        } while ($added)
        foreach ($childId in @($ownedIds | Where-Object { $_ -ne [int]$entry.processId })) {
            Stop-Process -Id $childId -Force -ErrorAction SilentlyContinue
        }
    }
    Stop-Process -Id $process.Id -Force
    Write-Output "已停止本项目 $($entry.role) PID $($entry.processId)"
}
if ($unsafe) { throw "存在未能安全识别的进程，保留清单供人工检查：$manifest" }
Remove-Item -LiteralPath $manifest -Force
