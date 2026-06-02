# Aurora Constellation Cursor

A luminous 3D glass cursor theme for Windows with a lightweight desktop effects layer.

![Aurora Constellation cursor theme](aurora-pack/aurora-constellation-preview.png)

## Features

- 17 distinct Windows cursor roles instead of reusing one pointer for every state
- Multi-size `.cur` files: `32`, `48`, `64`, and `96` pixels
- Pearlescent 3D glass pointer with icy-cyan bevels and lavender highlights
- Visible particle trail while the pointer moves
- Click feedback with a starburst and three expanding rings
- Click-through desktop overlay that does not block normal mouse input
- Per-user installation and startup entry; administrator privileges are not required
- One-command restore to the built-in Windows cursor scheme

The project intentionally does not draw a persistent starfield background. Effects appear only around pointer movement and clicks.

## Requirements

- Windows 10 or Windows 11
- Python 3.10 or newer
- PowerShell

Install the Python dependency:

```powershell
python -m pip install -r .\requirements.txt
```

## Install

From PowerShell in the project directory:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\apply_aurora_constellation.ps1
```

The installer:

1. Regenerates the cursor pack from the bundled source asset.
2. Installs the `.cur` files under `%LOCALAPPDATA%\Microsoft\Windows\Cursors\AuroraConstellation`.
3. Applies the complete cursor scheme for the current Windows user.
4. Disables the built-in Windows pointer trail.
5. Starts the particle effects layer and registers it for login startup.

## Restore Windows Defaults

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\restore_windows_default_cursor.ps1
```

This stops the effects layer, removes its startup entry, disables pointer trails, and restores the built-in Windows cursor scheme.

## Start Or Stop Effects Only

```powershell
.\start_aurora_constellation_fx.ps1
.\stop_aurora_constellation_fx.ps1
```

Stopping the effects layer does not uninstall the cursor theme.

## Project Layout

| Path | Purpose |
| --- | --- |
| `aurora_constellation_fx.py` | Click-through Win32 layered-window renderer for particle trails and click feedback |
| `generate_aurora_constellation_pack.py` | Generates the complete multi-size cursor pack |
| `aurora-assets/` | Transparent 3D glass arrow source asset |
| `aurora-pack/` | Generated cursor pack and preview images |
| `apply_aurora_constellation.ps1` | Installs and applies the theme |
| `restore_windows_default_cursor.ps1` | Restores the built-in Windows defaults |

## Notes

- The desktop effects layer uses `UpdateLayeredWindow` with per-pixel alpha transparency.
- Runtime files, local logs, registry backups, and image-generation intermediates are excluded from source control.
- Cursor and overlay settings are installed only for the current Windows user.

## License

Released under the [MIT License](LICENSE).
