<#
.SYNOPSIS
  Build indopac-wargame.exe with PyInstaller.

.EXAMPLE
  .\build_exe.ps1
  .\build_exe.ps1 -Clean
#>
param([switch]$Clean)

# Native tools (pip, PyInstaller) write progress to stderr. Do not let that
# abort the script; check $LASTEXITCODE after each call instead.
$ErrorActionPreference = "Continue"
$root = $PSScriptRoot
Set-Location $root

python -m pip show pyinstaller *> $null
if ($LASTEXITCODE -ne 0) {
  Write-Host "installing pyinstaller..."
  python -m pip install --upgrade pyinstaller
  if ($LASTEXITCODE -ne 0) { throw "pip install failed ($LASTEXITCODE)" }
}

if ($Clean) {
  Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue
}

python -m PyInstaller --noconfirm --onefile --name indopac-wargame `
  --add-data "viewer;viewer" `
  --add-data "scenarios;scenarios" `
  --hidden-import engine.llm `
  launcher.py
if ($LASTEXITCODE -ne 0) { throw "pyinstaller failed ($LASTEXITCODE)" }

Write-Host ""
Write-Host "built: $root\dist\indopac-wargame.exe"
Write-Host "run:   .\dist\indopac-wargame.exe"
