# Installiert LanguageTool lokal (Java 17 + LanguageTool-Server) fuer die Rechtschreibkorrektur.
# Wird vom Einstellungsfenster gestartet, wenn "LanguageTool zusaetzlich verwenden" angehakt wird.
# Manuell: powershell -ExecutionPolicy Bypass -File LanguageTool-Installieren.ps1

$ErrorActionPreference = 'Stop'
try {
    $ltDir = Join-Path $env:LOCALAPPDATA 'Programs\LanguageTool'

    # 1. Java 17+ (LanguageTool laeuft nicht mit Java 8)
    $findJava = {
        Get-ChildItem "$env:ProgramFiles\Microsoft", "$env:ProgramFiles\Eclipse Adoptium" -Recurse -Filter 'javaw.exe' -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match 'jdk-(1[7-9]|[2-9]\d)' } | Select-Object -First 1
    }
    $java = & $findJava
    if (-not $java) {
        Write-Host 'Installiere Java 17 (Microsoft OpenJDK) - bitte die Administrator-Abfrage bestaetigen ...'
        winget install --id Microsoft.OpenJDK.17 -e --accept-source-agreements --accept-package-agreements
        $java = & $findJava
    }
    if (-not $java) { throw 'Java 17 konnte nicht installiert werden.' }
    Write-Host "Java: $($java.FullName)"

    # 2. LanguageTool
    if (-not (Get-ChildItem $ltDir -Recurse -Filter 'languagetool-server.jar' -ErrorAction SilentlyContinue)) {
        Write-Host 'Lade LanguageTool herunter (ca. 240 MB, das dauert etwas) ...'
        $zip = Join-Path $env:TEMP 'LanguageTool-stable.zip'
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest 'https://languagetool.org/download/LanguageTool-stable.zip' -OutFile $zip -UseBasicParsing
        New-Item -ItemType Directory -Force $ltDir | Out-Null
        Write-Host 'Entpacke ...'
        Expand-Archive $zip -DestinationPath $ltDir -Force
        Remove-Item $zip
    }
    New-Item -ItemType Directory -Force $ltDir | Out-Null
    $java.FullName | Out-File (Join-Path $ltDir 'java.txt') -Encoding utf8
    Write-Host "LanguageTool installiert: $ltDir"
    Write-Host 'Fertig. Die LanguageTool-Tastenkombination ist nach dem ersten Start des Servers (ca. 10-30 s) bereit.'
} catch {
    Write-Host "FEHLER: $($_.Exception.Message)" -ForegroundColor Red
}
if (-not $env:RS_NOPAUSE) { Read-Host 'Enter zum Schliessen' | Out-Null }
