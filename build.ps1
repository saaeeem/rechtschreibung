# Baut dist\Rechtschreibung.exe (eine Datei, ohne Konsolenfenster). Wird auch von GitHub Actions verwendet.
# Lokal:  .\build.ps1   (erwartet die venv in .venv, sonst Python aus PATH)
# Nicht 'Stop': Windows PowerShell 5.1 wertet sonst die normalen Meldungen von PyInstaller (stderr) als Fehler.
# Entscheidend ist der Exit-Code weiter unten.
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$py = if (Test-Path '.venv\Scripts\python.exe') { '.venv\Scripts\python.exe' } else { 'python' }

& $py -m PyInstaller --noconfirm --clean --onefile --windowed --name Rechtschreibung `
    --paths src `
    --add-data "LanguageTool-Installieren.ps1;." `
    --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets `
    --exclude-module PySide6.QtPdf --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtQuick `
    --exclude-module PySide6.QtQml --exclude-module PySide6.QtMultimedia `
    src\run.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller fehlgeschlagen ($LASTEXITCODE)" }
Get-Item dist\Rechtschreibung.exe | Select-Object Name, Length
