# Installiert die Rechtschreibkorrektur v2 auf diesem PC (ohne LanguageTool, das ist optional).
# Quelle: neustes Release von https://github.com/saaeeem/rechtschreibung
# Lokal:  %LOCALAPPDATA%\Programs\Rechtschreibung\Rechtschreibung.exe
# Die Anwendung richtet Autostart und Startmenue beim ersten Start selbst ein und
# prueft bei jedem Start, ob es ein neueres Release gibt.
#
# Installation (PowerShell, ohne Administratorrechte):
#   irm https://github.com/saaeeem/rechtschreibung/releases/latest/download/Einrichten.ps1 | iex
#
# Claude ist optional: Das Skript fragt, ob Claude Code installiert werden soll. Ohne Claude
# funktioniert die Korrektur mit LanguageTool (lokal, gratis). Ohne Rueckfrage ohne Claude:
#   $env:RS_NO_CLAUDE = '1'; irm https://github.com/saaeeem/rechtschreibung/releases/latest/download/Einrichten.ps1 | iex
#
# Nutzung auf eigene Gefahr, ohne Gewaehr (siehe LICENSE im Repository).

$ErrorActionPreference = 'Stop'
$release = 'https://github.com/saaeeem/rechtschreibung/releases/latest/download/'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

# 1. Claude Code CLI (optional, fuer die Claude-Korrektur, braucht ein eigenes Claude-Abo)
$claude = Join-Path $env:USERPROFILE '.local\bin\claude.exe'
if (Test-Path $claude) {
    Write-Host "Claude Code vorhanden: $claude"
} elseif ($env:RS_NO_CLAUDE) {
    Write-Host 'Claude Code wird nicht installiert (RS_NO_CLAUDE).'
} else {
    Write-Host ''
    Write-Host 'Claude Code installieren? Beste Korrektur, braucht aber ein eigenes Claude-Abo (Pro/Max/Team).'
    Write-Host 'Ohne Claude korrigiert LanguageTool (gratis, lokal). Claude laesst sich spaeter nachinstallieren.'
    $answer = Read-Host 'Claude Code installieren? [j/n]'
    if ($answer -match '^[jJyY]') {
        Write-Host 'Installiere Claude Code CLI ...'
        Invoke-RestMethod https://claude.ai/install.ps1 | Invoke-Expression
    } else { Write-Host 'Ohne Claude weiter. Im Einstellungsfenster wird LanguageTool vorgeschlagen.' }
}

# 2. Anmeldung pruefen (nur wenn Claude Code installiert ist)
if (Test-Path $claude) {
    # Das Claude-Installationsprogramm traegt .local\bin nicht immer in den PATH ein ("not in your PATH").
    # Die Anwendung findet claude.exe auch so; fuer den Befehl "claude" im Terminal hier im Benutzer-PATH ergaenzen.
    $bin = Split-Path $claude
    $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not (($userPath -split ';') -contains $bin)) {
        [Environment]::SetEnvironmentVariable('Path', ((@($userPath, $bin) | Where-Object { $_ }) -join ';'), 'User')
        Write-Host "PATH ergaenzt: $bin"
    }
    $env:Path = "$env:Path;$bin"
    $status = & $claude auth status 2>$null | Out-String
    if ($status -notmatch '"loggedIn":\s*true') {
        Write-Host 'Bitte im Browser mit dem eigenen Claude-Konto anmelden ...'
        & $claude auth login
    }
}

# 3. Laufende Version beenden (v2 und eine alte v1 mit AutoHotkey)
$target = Join-Path $env:LOCALAPPDATA 'Programs\Rechtschreibung'
Get-Process Rechtschreibung -ErrorAction SilentlyContinue | Stop-Process -Force
Get-CimInstance Win32_Process -Filter "Name LIKE 'AutoHotkey%'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -like '*Rechtschreibung.ahk*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# 4. Anwendung vom neusten Release herunterladen und lokal installieren
New-Item -ItemType Directory -Force $target | Out-Null
$exe = Join-Path $target 'Rechtschreibung.exe'
$tmp = Join-Path $target 'Rechtschreibung.download.exe'
# update.json (Manifest des Releases) nennt Datei und Pruefsumme
$manifest = Invoke-RestMethod ($release + 'update.json') -UseBasicParsing
$asset = $manifest.assets.windows
Write-Host "Lade $($asset.file) ($($manifest.version)) ..."
Invoke-WebRequest "https://github.com/saaeeem/rechtschreibung/releases/download/$($manifest.version)/$($asset.file)" -OutFile $tmp -UseBasicParsing
if ((Get-FileHash $tmp -Algorithm SHA256).Hash -ne $asset.sha256) { Remove-Item $tmp; throw 'Download beschaedigt (Pruefsumme stimmt nicht).' }
Move-Item $tmp $exe -Force
# Reste von v1 entfernen (settings.ini bleibt: v2 uebernimmt daraus die Einstellungen)
Remove-Item (Join-Path $target 'Rechtschreibung.ahk'), (Join-Path $target 'Rechtschreibung.bak.ahk'),
    (Join-Path $target 'source.ini'), (Join-Path $target 'Archiv') -Recurse -ErrorAction SilentlyContinue
Write-Host "Installiert: $exe"

# 5. Starten mit Einstellungsfenster (richtet Autostart und Startmenue ein)
Start-Process $exe -ArgumentList '--settings'
Write-Host 'Fertig. Bitte im Fenster die Tastenkombinationen waehlen.'
if ($Host.Name -eq 'ConsoleHost' -and -not $env:RS_NOPAUSE) { Read-Host 'Enter zum Schliessen' | Out-Null }
