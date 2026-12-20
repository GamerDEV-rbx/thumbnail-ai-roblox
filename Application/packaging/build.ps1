# Empacota o app em C:\Users\YOUR_USER\ThumbAI\dist\ThumbnailAI (fora do OneDrive).
# Uso: powershell -ExecutionPolicy Bypass -File Application\packaging\build.ps1
$ErrorActionPreference = 'Stop'
$py = 'C:\Users\YOUR_USER\ThumbAI\appvenv\Scripts\python.exe'
$app = Split-Path $PSScriptRoot -Parent
$root = Split-Path $app -Parent
$dist = 'C:\Users\YOUR_USER\ThumbAI\app'

& $py -m pip install --quiet "pyinstaller>=6,<7"
& $py "$PSScriptRoot\make_icon.py"
& $py -m PyInstaller --noconfirm --clean --distpath $dist --workpath 'C:\Users\YOUR_USER\ThumbAI\build' "$PSScriptRoot\ThumbnailAI.spec"

# O .exe descobre a raiz do projeto (Model, References, Outputs) por este arquivo
$json = '{"project_root": ' + ((ConvertTo-Json $root)) + '}'
[System.IO.File]::WriteAllText("$dist\ThumbnailAI\app_paths.json", $json, (New-Object System.Text.UTF8Encoding $false))
Write-Host "Pronto: $dist\ThumbnailAI\ThumbnailAI.exe e ThumbnailAI-Studio.exe"
