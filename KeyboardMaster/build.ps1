# Build dist\KeyboardMaster.exe (single file, no console).
# Usage:  powershell -ExecutionPolicy Bypass -File build.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) { py -3 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -q pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name KeyboardMaster --icon assets\icon.ico `
    --add-data "ui;ui" `
    --exclude-module tkinter --exclude-module unittest --exclude-module pydoc `
    keyboard_master.py
Get-Item dist\KeyboardMaster.exe | Select-Object Name, @{n = "MB"; e = { [math]::Round($_.Length / 1MB, 1) } }
