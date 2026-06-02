$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$stopFxScript = Join-Path $root "stop_aurora_constellation_fx.ps1"
$runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$cursorKey = "HKCU:\Control Panel\Cursors"

if (Test-Path -LiteralPath $stopFxScript) {
    & $stopFxScript -Quiet
}
Remove-ItemProperty -Path $runKey -Name "CelestialCursorFX" -ErrorAction SilentlyContinue
Remove-ItemProperty -Path $runKey -Name "AuroraConstellationFX" -ErrorAction SilentlyContinue

Get-CimInstance Win32_Process |
    Where-Object {
        $_.Name -like "python*" -and (
            $_.CommandLine -like "*celestial_cursor_fx.py*" -or
            $_.CommandLine -like "*aurora_constellation_fx.py*"
        )
    } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

$cursorRoles = @(
    "(default)",
    "Arrow",
    "Help",
    "AppStarting",
    "Wait",
    "Crosshair",
    "IBeam",
    "NWPen",
    "No",
    "SizeNS",
    "SizeWE",
    "SizeNWSE",
    "SizeNESW",
    "SizeAll",
    "UpArrow",
    "Hand",
    "Pin",
    "Person"
)

foreach ($role in $cursorRoles) {
    Set-ItemProperty -Path $cursorKey -Name $role -Value ""
}
Set-ItemProperty -Path $cursorKey -Name "Scheme Source" -Value 0
Set-ItemProperty -Path $cursorKey -Name "CursorBaseSize" -Value 32

Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class WindowsDefaultCursorSettings {
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool SystemParametersInfo(
        uint uiAction, uint uiParam, IntPtr pvParam, uint fWinIni);
}
"@

$SPI_SETCURSORS = 0x0057
$SPI_SETMOUSETRAILS = 0x005D
$SPIF_UPDATEINIFILE = 0x0001
$SPIF_SENDCHANGE = 0x0002
$flags = $SPIF_UPDATEINIFILE -bor $SPIF_SENDCHANGE

if (-not [WindowsDefaultCursorSettings]::SystemParametersInfo($SPI_SETMOUSETRAILS, 0, [IntPtr]::Zero, $flags)) {
    throw "Could not disable pointer trails."
}
if (-not [WindowsDefaultCursorSettings]::SystemParametersInfo($SPI_SETCURSORS, 0, [IntPtr]::Zero, 0)) {
    throw "Could not reload the Windows default cursors."
}

Remove-Item -LiteralPath (Join-Path $root "cursor-fx.pid") -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath (Join-Path $root "cursor-fx-state.json") -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath (Join-Path $root "cursor-fx.trigger") -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath (Join-Path $root "aurora-fx.pid") -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath (Join-Path $root "aurora-fx-state.json") -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath (Join-Path $root "aurora-fx-state.tmp") -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath (Join-Path $root "aurora-fx.trigger") -Force -ErrorAction SilentlyContinue

Write-Host "Restored the Windows default cursor scheme."
Write-Host "Disabled native pointer trails and removed desktop cursor FX startup."
