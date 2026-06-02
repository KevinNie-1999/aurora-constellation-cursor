param(
    [switch]$KeepStartup,
    [switch]$Quiet
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $root "aurora-fx.pid"
$stateFile = Join-Path $root "aurora-fx-state.json"
$tempStateFile = Join-Path $root "aurora-fx-state.tmp"
$runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"

if (-not $KeepStartup) {
    Remove-ItemProperty -Path $runKey -Name "AuroraConstellationFX" -ErrorAction SilentlyContinue
}

Get-CimInstance Win32_Process |
    Where-Object { $_.Name -like "python*" -and $_.CommandLine -like "*aurora_constellation_fx.py*" } |
    ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        if (-not $Quiet) {
            Write-Host "Stopped Aurora Constellation FX: PID $($_.ProcessId)"
        }
    }

Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $stateFile -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $tempStateFile -Force -ErrorAction SilentlyContinue
