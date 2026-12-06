# Build dist\KeyboardMaster.exe (single file, native frameless WebView2 window, no console).
# Usage:  powershell -ExecutionPolicy Bypass -File build.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) { py -3 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -q pyinstaller pywebview
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name KeyboardMaster --icon assets\icon.ico `
    --add-data "ui;ui" `
    --add-data "assets\icon.ico;assets" `
    --collect-data webview --collect-binaries webview `
    --hidden-import webview.platforms.winforms --hidden-import webview.platforms.edgechromium `
    --collect-all pythonnet --collect-all clr_loader `
    --exclude-module tkinter --exclude-module unittest --exclude-module pydoc `
    --exclude-module webview.platforms.android --exclude-module webview.platforms.cocoa `
    --exclude-module webview.platforms.gtk --exclude-module webview.platforms.qt `
    keyboard_master.py

# Tell Windows File Explorer to refresh its cached icon for the rebuilt exe
ie4uinit.exe -show 2>$null
.\.venv\Scripts\python.exe -c "import ctypes; ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)"
Get-Item dist\KeyboardMaster.exe | Select-Object Name, @{n = "MB"; e = { [math]::Round($_.Length / 1MB, 1) } }
