$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$restoreDefaultScript = Join-Path $root "restore_windows_default_cursor.ps1"
& $restoreDefaultScript
