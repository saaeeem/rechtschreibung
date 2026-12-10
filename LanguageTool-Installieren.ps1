# Installiert LanguageTool lokal (Java 17 + LanguageTool-Server), ohne Administratorrechte.
# Ab v2.1.3 installiert normalerweise der Einrichtungsassistent der Anwendung (Tray-Menue
# "Komponenten verwalten ..."). Dieses Skript ist der Weg von Hand, mit demselben Ergebnis:
#   powershell -ExecutionPolicy Bypass -File LanguageTool-Installieren.ps1
# Alles landet in %LOCALAPPDATA%\Programs\LanguageTool (Entfernen: diesen Ordner loeschen).
# Ist kein Java 17+ vorhanden, wird Eclipse Temurin JRE 17 nur dort abgelegt (LanguageTool\jre).

$ErrorActionPreference = 'Stop'
try {
    $ltDir = Join-Path $env:LOCALAPPDATA 'Programs\LanguageTool'
    New-Item -ItemType Directory -Force $ltDir | Out-Null
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

    # 1. Java 17+ (LanguageTool laeuft nicht mit Java 8): vorhandenes verwenden, sonst Temurin JRE laden
    $findJava = {
        Get-ChildItem (Join-Path $ltDir 'jre'), "$env:ProgramFiles\Microsoft", "$env:ProgramFiles\Eclipse Adoptium" -Recurse -Filter 'javaw.exe' -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match 'jdk-(1[7-9]|[2-9]\d)' } | Select-Object -First 1
    }
    $java = & $findJava
    if (-not $java) {
        $arch = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'aarch64' } else { 'x64' }
        Write-Host "Lade Java 17 (Eclipse Temurin JRE, $arch) ..."
        $zip = Join-Path $env:TEMP 'rs-jre17.zip'
        Invoke-WebRequest "https://api.adoptium.net/v3/binary/latest/17/ga/windows/$arch/jre/hotspot/normal/eclipse" -OutFile $zip -UseBasicParsing
        $jre = Join-Path $ltDir 'jre'
        Remove-Item $jre -Recurse -Force -ErrorAction SilentlyContinue
        Expand-Archive $zip -DestinationPath $jre -Force
        Remove-Item $zip
        $java = & $findJava
    }
    if (-not $java) { throw 'Java 17 konnte nicht installiert werden.' }
    Write-Host "Java: $($java.FullName)"

    # 2. LanguageTool
    if (-not (Get-ChildItem $ltDir -Recurse -Filter 'languagetool-server.jar' -ErrorAction SilentlyContinue)) {
        Write-Host 'Lade LanguageTool herunter (ca. 240 MB, das dauert etwas) ...'
        $zip = Join-Path $env:TEMP 'LanguageTool-stable.zip'
        Invoke-WebRequest 'https://languagetool.org/download/LanguageTool-stable.zip' -OutFile $zip -UseBasicParsing
        Write-Host 'Entpacke ...'
        Expand-Archive $zip -DestinationPath $ltDir -Force
        Remove-Item $zip
    }
    $java.FullName | Out-File (Join-Path $ltDir 'java.txt') -Encoding utf8
    Write-Host "LanguageTool installiert: $ltDir"
    Write-Host 'Fertig. Die LanguageTool-Tastenkombination ist nach dem ersten Start des Servers (ca. 10-30 s) bereit.'
} catch {
    Write-Host "FEHLER: $($_.Exception.Message)" -ForegroundColor Red
}
if (-not $env:RS_NOPAUSE) { Read-Host 'Enter zum Schliessen' | Out-Null }
