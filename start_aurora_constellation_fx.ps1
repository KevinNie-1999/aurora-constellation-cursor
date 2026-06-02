param(
    [switch]$Quiet
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$script = Join-Path $root "aurora_constellation_fx.py"
$pidFile = Join-Path $root "aurora-fx.pid"
$stateFile = Join-Path $root "aurora-fx-state.json"
$tempStateFile = Join-Path $root "aurora-fx-state.tmp"

Get-CimInstance Win32_Process |
    Where-Object { $_.Name -like "python*" -and $_.CommandLine -like "*aurora_constellation_fx.py*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $stateFile -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $tempStateFile -Force -ErrorAction SilentlyContinue

$python = python -c "import sys; print(sys.executable)"
$pythonw = Join-Path (Split-Path $python.Trim() -Parent) "pythonw.exe"
if (-not (Test-Path -LiteralPath $pythonw)) {
    throw "Could not locate the real pythonw.exe next to $python"
}
$process = Start-Process -FilePath $pythonw -ArgumentList "`"$script`"" -WindowStyle Hidden -PassThru

for ($attempt = 0; $attempt -lt 30; $attempt++) {
    Start-Sleep -Milliseconds 100
    if ((Test-Path -LiteralPath $pidFile) -and (Test-Path -LiteralPath $stateFile) -and -not $process.HasExited) {
        if (-not $Quiet) {
            Write-Host "Started Aurora Constellation FX: PID $(Get-Content -LiteralPath $pidFile -Raw)"
        }
        exit 0
    }
    if ($process.HasExited) {
        break
    }
}

throw "Aurora Constellation FX did not start. Check aurora-fx.log for details."
