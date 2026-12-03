# Installiert die Rechtschreibkorrektur auf diesem PC (ohne LanguageTool, das ist optional).
# Quelle: neustes Release von https://github.com/saaeeem/rechtschreibung
# Lokal:  %LOCALAPPDATA%\Programs\Rechtschreibung\Rechtschreibung.ahk
# Die Anwendung prueft danach bei jedem Start, ob es ein neueres Release gibt, und installiert es.
#
# Installation (PowerShell, ohne Administratorrechte):
#   irm https://github.com/saaeeem/rechtschreibung/releases/latest/download/Einrichten.ps1 | iex
#
# Nutzung auf eigene Gefahr, ohne Gewaehr (siehe LICENSE im Repository).

$ErrorActionPreference = 'Stop'
$release = 'https://github.com/saaeeem/rechtschreibung/releases/latest/download/'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

# 1. AutoHotkey v2
$ahkExe = Get-ChildItem "$env:ProgramFiles\AutoHotkey", "$env:LOCALAPPDATA\Programs\AutoHotkey" -Recurse -Filter 'AutoHotkey64.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $ahkExe) {
    Write-Host 'Installiere AutoHotkey v2 ...'
    winget install --id AutoHotkey.AutoHotkey -e --accept-source-agreements --accept-package-agreements
} else { Write-Host "AutoHotkey vorhanden: $($ahkExe.FullName)" }

# 2. Claude Code CLI (fuer die Claude-Korrektur, braucht ein eigenes Claude-Abo)
$claude = Join-Path $env:USERPROFILE '.local\bin\claude.exe'
if (-not (Test-Path $claude)) {
    Write-Host 'Installiere Claude Code CLI ...'
    Invoke-RestMethod https://claude.ai/install.ps1 | Invoke-Expression
} else { Write-Host "Claude Code vorhanden: $claude" }

# 3. Anmeldung pruefen
if (Test-Path $claude) {
    $status = & $claude auth status 2>$null | Out-String
    if ($status -notmatch '"loggedIn":\s*true') {
        Write-Host 'Bitte im Browser mit dem eigenen Claude-Konto anmelden ...'
        & $claude auth login
    }
}

# 4. Anwendung vom neusten Release herunterladen und lokal installieren
$target = Join-Path $env:LOCALAPPDATA 'Programs\Rechtschreibung'
New-Item -ItemType Directory -Force $target | Out-Null
$local = Join-Path $target 'Rechtschreibung.ahk'
foreach ($f in 'Rechtschreibung.ahk', 'LanguageTool-Installieren.ps1') {
    Write-Host "Lade $f ..."
    Invoke-WebRequest ($release + $f) -OutFile (Join-Path $target $f) -UseBasicParsing
}
# Reste frueherer Versionen (Update ueber einen Netzwerk-/Cloud-Ordner) entfernen
Remove-Item (Join-Path $target 'source.ini'), (Join-Path $target 'Archiv'), (Join-Path $target 'Rechtschreibung.bak.ahk') -Recurse -ErrorAction SilentlyContinue
Write-Host "Installiert: $local"

# 5. Autostart-Verknuepfung
$lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'Rechtschreibung.lnk'
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = $local
$s.WorkingDirectory = $target
$s.Save()
Write-Host "Autostart eingerichtet: $lnk"

# 6. Startmenue-Verknuepfung zum Aendern der Tastenkombinationen
$menuLnk = Join-Path ([Environment]::GetFolderPath('Programs')) 'Rechtschreibung - Tastenkombinationen.lnk'
$m = (New-Object -ComObject WScript.Shell).CreateShortcut($menuLnk)
$m.TargetPath = $local
$m.Arguments = '/einstellungen'
$m.WorkingDirectory = $target
$m.Save()
Write-Host "Startmenue: $menuLnk"

# 7. Starten mit Einstellungsfenster (ersetzt eine bereits laufende Instanz)
Start-Process $local -ArgumentList '/einstellungen'
Write-Host 'Fertig. Bitte im Fenster die Tastenkombinationen waehlen.'
if ($Host.Name -eq 'ConsoleHost' -and -not $env:RS_NOPAUSE) { Read-Host 'Enter zum Schliessen' | Out-Null }
