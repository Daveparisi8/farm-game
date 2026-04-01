$ErrorActionPreference = "Stop"

$python = "C:/Users/david/AppData/Local/Programs/Python/Python313/python.exe"

& $python -m pip install --upgrade pyinstaller

& $python -m PyInstaller `
  --noconfirm `
  --clean `
  --name Farmgame `
  --onedir `
  --add-data "assets;assets" `
  --add-data "data;data" `
  src/main.py

Write-Host "Build complete: dist/Farmgame/Farmgame.exe"
