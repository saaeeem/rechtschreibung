# Installiert Rechtschreibung auf diesem PC und oeffnet den Einrichtungsassistenten.
# Quelle: neustes Release von https://github.com/saaeeem/rechtschreibung
# Lokal:  %LOCALAPPDATA%\Programs\Rechtschreibung\Rechtschreibung.exe
#
# Installation (PowerShell, ohne Administratorrechte):
#   irm https://github.com/saaeeem/rechtschreibung/releases/latest/download/Einrichten.ps1 | iex
#
# Ab v2.1.3 laedt dieses Skript nur noch die Anwendung (update.json, SHA-256-Pruefung) und startet sie mit
# --setup. Im Fenster waehlt man aus, was eingerichtet wird: Claude Code CLI, LanguageTool (Java 17),
# Autostart, Startmenue, Sprachen. Die Anwendung prueft danach bei jedem Start, ob es ein neueres Release gibt.
#
# Optionen (vor dem Befehl im selben Fenster setzen):
#   $env:RS_NO_CLAUDE = '1'     Claude ist im Assistenten nicht vorausgewaehlt
#   $env:RS_TAG = 'v2.1.4'      bestimmtes Release statt des neusten (z. B. Vorabversion zum Testen)
#
# Nutzung auf eigene Gefahr, ohne Gewaehr (siehe LICENSE im Repository).

$ErrorActionPreference = 'Stop'
$repo = 'https://github.com/saaeeem/rechtschreibung'
$release = if ($env:RS_TAG) { "$repo/releases/download/$($env:RS_TAG)/" } else { "$repo/releases/latest/download/" }
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

# 1. Laufende Version beenden (v2 und eine alte v1 mit AutoHotkey)
$target = Join-Path $env:LOCALAPPDATA 'Programs\Rechtschreibung'
Get-Process Rechtschreibung -ErrorAction SilentlyContinue | Stop-Process -Force
Get-CimInstance Win32_Process -Filter "Name LIKE 'AutoHotkey%'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -like '*Rechtschreibung.ahk*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# 2. Anwendung herunterladen, Pruefsumme kontrollieren und lokal installieren
New-Item -ItemType Directory -Force $target | Out-Null
$exe = Join-Path $target 'Rechtschreibung.exe'
$tmp = Join-Path $target 'Rechtschreibung.download.exe'
# update.json (Manifest des Releases) nennt Datei und Pruefsumme
$manifest = Invoke-RestMethod ($release + 'update.json') -UseBasicParsing
$asset = $manifest.assets.windows
Write-Host "Lade $($asset.file) ($($manifest.version)) ..."
Invoke-WebRequest "$repo/releases/download/$($manifest.version)/$($asset.file)" -OutFile $tmp -UseBasicParsing
if ((Get-FileHash $tmp -Algorithm SHA256).Hash -ne $asset.sha256) { Remove-Item $tmp; throw 'Download beschaedigt (Pruefsumme stimmt nicht).' }
Move-Item $tmp $exe -Force
# Reste von v1 entfernen (settings.ini bleibt: v2 uebernimmt daraus die Einstellungen)
Remove-Item (Join-Path $target 'Rechtschreibung.ahk'), (Join-Path $target 'Rechtschreibung.bak.ahk'),
    (Join-Path $target 'source.ini'), (Join-Path $target 'Archiv') -Recurse -ErrorAction SilentlyContinue
Write-Host "Installiert: $exe"

# 3. Starten mit dem Einrichtungsassistenten (RS_NO_CLAUDE wird an die Anwendung vererbt)
Start-Process $exe -ArgumentList '--setup'
Write-Host 'Fertig. Bitte im Fenster "Einrichten" auswaehlen, was installiert werden soll.'
