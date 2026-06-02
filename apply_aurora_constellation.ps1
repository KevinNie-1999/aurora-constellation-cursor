$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$buildFolder = Join-Path $root "aurora-pack"
$manifestPath = Join-Path $buildFolder "manifest.json"
$cursorFolder = Join-Path $env:LOCALAPPDATA "Microsoft\Windows\Cursors\AuroraConstellation"
$backupFolder = Join-Path $root "cursor-backup"
$cursorKey = "HKCU:\Control Panel\Cursors"
$schemesKey = "HKCU:\Control Panel\Cursors\Schemes"
$runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$startScript = Join-Path $root "start_aurora_constellation_fx.ps1"
$stopScript = Join-Path $root "stop_aurora_constellation_fx.ps1"

python (Join-Path $root "generate_aurora_constellation_pack.py")
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $manifestPath)) {
    throw "Could not generate the Aurora Constellation cursor pack."
}

& $stopScript -KeepStartup -Quiet
Remove-ItemProperty -Path $runKey -Name "CelestialCursorFX" -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process |
    Where-Object { $_.Name -like "python*" -and $_.CommandLine -like "*celestial_cursor_fx.py*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

New-Item -ItemType Directory -Path $cursorFolder -Force | Out-Null
New-Item -ItemType Directory -Path $backupFolder -Force | Out-Null
if (-not (Test-Path -LiteralPath $schemesKey)) {
    New-Item -Path $schemesKey -Force | Out-Null
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
reg.exe export "HKCU\Control Panel\Cursors" (Join-Path $backupFolder "windows-default-before-aurora-$timestamp.reg") /y | Out-Null
reg.exe export "HKCU\Control Panel\Mouse" (Join-Path $backupFolder "mouse-default-before-aurora-$timestamp.reg") /y | Out-Null

Copy-Item -Path (Join-Path $buildFolder "*.cur") -Destination $cursorFolder -Force
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
$cursorPaths = @{}
foreach ($property in $manifest.roles.PSObject.Properties) {
    $cursorPaths[$property.Name] = Join-Path $cursorFolder $property.Value
    Set-ItemProperty -Path $cursorKey -Name $property.Name -Value $cursorPaths[$property.Name]
}

Set-ItemProperty -Path $cursorKey -Name "(default)" -Value $manifest.name
Set-ItemProperty -Path $cursorKey -Name "Scheme Source" -Value 0
Set-ItemProperty -Path $cursorKey -Name "CursorBaseSize" -Value 48

$schemeOrder = @(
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
$schemeValue = ($schemeOrder | ForEach-Object { $cursorPaths[$_] }) -join ","
Set-ItemProperty -Path $schemesKey -Name $manifest.name -Value $schemeValue

Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class AuroraCursorSettings {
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

if (-not [AuroraCursorSettings]::SystemParametersInfo($SPI_SETMOUSETRAILS, 0, [IntPtr]::Zero, $flags)) {
    throw "Could not disable the Windows pointer trail."
}
if (-not [AuroraCursorSettings]::SystemParametersInfo($SPI_SETCURSORS, 0, [IntPtr]::Zero, 0)) {
    throw "Could not reload the Aurora Constellation cursors."
}

$startupCommand = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$startScript`" -Quiet"
Set-ItemProperty -Path $runKey -Name "AuroraConstellationFX" -Value $startupCommand
& $startScript

Write-Host "Applied the complete Aurora Constellation cursor theme."
Write-Host "Installed $(@($manifest.roles.PSObject.Properties).Count) distinct cursor roles."
Write-Host "Disabled native pointer trails and enabled Aurora Constellation FX startup."
