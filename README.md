# Rechtschreibung

Markierten Text in jedem Programm per Tastenkombination korrigieren und an gleicher Stelle ersetzen. Mehrere Sprachen, Oberfläche Deutsch oder Englisch, Darkmode. Windows, AutoHotkey v2.

*Correct selected text in any program with a key combination. Several languages, interface in English or German, dark mode.*

## Installation

In **PowerShell** (ohne Administratorrechte) ausführen:

```powershell
irm https://github.com/saaeeem/rechtschreibung/releases/latest/download/Einrichten.ps1 | iex
```

Das Skript installiert bei Bedarf AutoHotkey v2 und Claude Code, fragt nach der Claude-Anmeldung, legt die Anwendung lokal ab, richtet den Autostart ein und öffnet zum Schluss das Einstellungsfenster.

**LanguageTool** ist standardmässig aus. Wer es möchte, setzt im Einstellungsfenster den Haken «LanguageTool verwenden». Dann werden Java 17 (Administrator-Abfrage) und LanguageTool (ca. 240 MB) installiert.

**Einstellungen ändern:** Tray-Symbol (Doppelklick) oder Startmenü → «Rechtschreibung - Tastenkombinationen».

**Deinstallieren:** Tray-Symbol → Beenden, dann `%LOCALAPPDATA%\Programs\Rechtschreibung` und die Verknüpfungen «Rechtschreibung» im Autostart (`shell:startup`) und im Startmenü löschen. Optional `%LOCALAPPDATA%\Programs\LanguageTool`.

## Funktionen

| Engine | Standard-Taste | Qualität | Daten | Kosten |
|---|---|---|---|---|
| **Claude** (Claude Code CLI) | Ctrl+Alt+Q | sehr gut, auch Grammatik und Satzbau | Text geht an Anthropic | eigenes Claude-Abo nötig (Pro/Max/Team) |
| **LanguageTool** (optional, lokal) | Ctrl+Alt+W | einfacher: Regeln und Wörterbuch | **bleibt auf dem PC** | gratis |

Im Einstellungsfenster wählbar:
- **Sprache der Oberfläche:** English (Standard) oder Deutsch
- **Korrektursprache:** Englisch (USA, Standard), Englisch (UK), Deutsch (Schweiz, mit «ss»), Deutsch (Deutschland), Deutsch (Österreich), Französisch (Schweiz), Französisch (Frankreich), Italienisch, Spanisch
- **Claude und LanguageTool** einzeln ein- oder ausschalten, je mit eigener Tastenkombination
- **Einblendungen** einzeln ausschalten: Meldungen unten rechts (Windows-Benachrichtigung) und Hinweise neben dem Text
- Alle Fenster und Meldungen im **Darkmode**

Versionen heissen `saaeeem-rechtschreibung_v<Nummer>-<Jahr>`, z. B. `saaeeem-rechtschreibung_v1.1-2026`. Die installierte Version steht im Einstellungsfenster und im Tooltip des Tray-Symbols.

## ⚠️ Haftungsausschluss

Dies ist ein privates Hobbyprojekt. Die Software wird **ohne jede Gewähr** zur Verfügung gestellt («as is»). Es gibt keine Garantie für Funktion, Richtigkeit der Korrekturen, Verfügbarkeit oder Support.

- Die Nutzung erfolgt **auf eigene Gefahr und eigene Verantwortung**.
- Für Schäden jeglicher Art, z. B. falsch korrigierte oder verlorene Texte, Datenverlust oder Probleme am PC, übernehme ich **keine Haftung**, soweit gesetzlich zulässig.
- Mit der Claude-Korrektur wird der markierte Text an Anthropic übermittelt. Ob das für Ihre Inhalte zulässig ist (z. B. vertrauliche Geschäftsdaten), müssen Sie selbst bzw. Ihr Arbeitgeber beurteilen.
- Das Skript aktualisiert sich beim Start automatisch aus diesem Repository.
- Es besteht kein Zusammenhang mit Anthropic, LanguageTool oder AutoHotkey.

## Open Source

Der Code steht unter der [MIT-Lizenz](LICENSE): Alle dürfen ihn frei verwenden, verändern, weitergeben und in eigene Projekte übernehmen, auch kommerziell, ohne zu fragen. Einzige Bedingung: Der Lizenztext bleibt bei Kopien dabei.

**Fehler melden und Verbesserungen vorschlagen:**
- **[Issues](https://github.com/saaeeem/rechtschreibung/issues)**: Fehler melden oder konkrete Wünsche erfassen
- **[Discussions](https://github.com/saaeeem/rechtschreibung/discussions)**: Fragen, Ideen und Austausch
- **Pull Requests**: eigene Änderungen direkt vorschlagen

---

# Für Entwickler und KI-Assistenten

## Dateien
| Ort | Datei | Rolle |
|---|---|---|
| Repository | `Rechtschreibung.ahk` | die Anwendung |
| Repository | `Einrichten.ps1` | Installation auf einem PC (lädt vom neusten Release) |
| Repository | `LanguageTool-Installieren.ps1` | installiert Java 17 und LanguageTool. Wird vom Einstellungsfenster gestartet, wenn der LanguageTool-Haken gesetzt ist und LanguageTool fehlt |
| Repository | `README.md`, `LICENSE`, `.gitignore` | Beschreibung, Lizenz, ausgeschlossene Dateien |
| `%LOCALAPPDATA%\Programs\Rechtschreibung\` | `Rechtschreibung.ahk`, `LanguageTool-Installieren.ps1` | installierte Kopie. **Nicht bearbeiten**, wird beim Update überschrieben |
| lokal | `settings.ini` | Einstellungen **pro PC**: `[Tasten] Claude=^!q`, `LanguageTool=^!w`, `[Claude] Aktiv=0/1`, `[LanguageTool] Aktiv=0/1`, `[Sprache] Oberflaeche=en/de`, `Korrektur=en-US/…`, `[Anzeige] Benachrichtigung=0/1`, `Hinweis=0/1`. Fehlt die Datei, erscheint beim Start das Einstellungsfenster (neu: Englisch / en-US). Fehlt nur `[Sprache]` (Installation von vor v1.1), gilt Deutsch / de-CH. **Nie ins Repository** |
| `%LOCALAPPDATA%\Programs\LanguageTool\` | `LanguageTool-x.y\languagetool-server.jar`, `java.txt` | lokaler LanguageTool-Server. `java.txt` enthält den Pfad zu Java 17+ |
| Autostart (`shell:startup`) | `Rechtschreibung.lnk` | startet die installierte Kopie |
| Startmenü | `Rechtschreibung - Tastenkombinationen.lnk` | startet sie mit `/einstellungen` |

## Update und Veröffentlichung
- **Nur beim Start** (20 s verzögert, `UPDATE_DELAY`, damit das Netzwerk bereit ist) lädt `CheckForUpdate` die Datei `Rechtschreibung.ahk` vom **neusten Release** (`RELEASE_URL` = `https://github.com/saaeeem/rechtschreibung/releases/latest/download/`).
- Ist sie anders als die lokale Version, wird sie mit `AutoHotkey64.exe /validate` geprüft, lokal kopiert (zusammen mit `LanguageTool-Installieren.ps1`) und `Reload()` ausgeführt. Offline oder bei Fehlern passiert **still nichts**. Eine fehlerhafte Version wird nicht installiert, es erscheint nur eine Meldung (`Notify`).
- Nur die installierte Kopie in `%LOCALAPPDATA%\Programs\Rechtschreibung` aktualisiert sich, nie eine Datei im Repository-Ordner.
- **Ein Push allein verteilt nichts.** Erst ein neues Release auf GitHub erreicht alle PCs.

### Versionsschema
- Name: `saaeeem-rechtschreibung_v<Haupt>.<Neben>-<Jahr>`, z. B. `saaeeem-rechtschreibung_v1.1-2026`. Tag auf GitHub: `v<Haupt>.<Neben>` (z. B. `v1.1`), Release-Titel: der ganze Name.
- Im Skript oben `APP_VERSION` (und bei Jahreswechsel `APP_YEAR`) **vor jedem Release erhöhen**. Kleine Änderungen: Nebennummer +1, grosse Umbauten: Hauptnummer +1.
- Der Dateiname `Rechtschreibung.ahk` bleibt **immer gleich**, sonst finden installierte PCs keine Updates mehr.

### Neue Version veröffentlichen
1. `APP_VERSION` erhöhen, Änderungen prüfen (siehe unten), committen und pushen (GitHub Desktop).
2. Auf GitHub → **Releases** → **Draft a new release**: Tag `v1.2` usw., Titel `saaeeem-rechtschreibung_v1.2-2026`, kurze Beschreibung.
3. Als Dateien anhängen: `Rechtschreibung.ahk`, `Einrichten.ps1`, `LanguageTool-Installieren.ps1`. Die Download-Adressen funktionieren nur, wenn diese drei Dateien **im Release angehängt** sind.
4. **Publish release.** Alle PCs übernehmen die Version beim nächsten Start.

### Rückgängig machen
Ein neues Release mit der älteren Datei veröffentlichen (ältere Stände: Git-Verlauf oder frühere Releases). Ein Release nur zu löschen genügt nicht immer, weil «latest» dann auf das vorherige zeigt, das aber nur PCs erreicht, die noch neuer sind als dieses.

## Einstellungen
- **Einstellungsfenster** (`ShowSettings`): erscheint automatisch, wenn `settings.ini` fehlt, sowie mit `/einstellungen` (Einrichten.ps1, Startmenü) und über das Tray-Symbol.
- Sprache der Oberfläche und Korrektursprache: Auswahllisten (`UI_LANGS`, `CORR_LANGS`). Alle Texte der Oberfläche stehen zweisprachig in `TEXTS` und werden mit `Tr(key, args*)` geholt. Eine neue Meldung immer dort in **beiden** Sprachen ergänzen. Hinweis: Die Funktion heisst `Tr`, weil in AutoHotkey v2 eine lokale Variable `t` eine Funktion `T` verdecken würde.
- Haken «Claude verwenden» / «LanguageTool verwenden»: beide einzeln abwählbar. Mindestens eine Korrektur mit Tastenkombination muss aktiv sein.
- Haken «LanguageTool verwenden»: Wird er gesetzt und LanguageTool fehlt (`LTInstalled`), fragt das Skript nach und startet `LanguageTool-Installieren.ps1` (`LTInstallerPath`: lokal neben dem Skript, sonst vom neusten Release) in einem eigenen Fenster.
- Prüfungen: mindestens eine Kombination, beide verschieden, mit Ctrl/Alt/Win. Ein leeres Feld deaktiviert die Kombination.
- `RegisterHotkeys` registriert neue Kombinationen sofort, ohne Neustart.
- Wird LanguageTool abgewählt, beendet `StopLTServer` den Server sofort (etwa 1 GB RAM). Beendet werden **nur** Java-Prozesse mit `languagetool-server.jar` in der Befehlszeile.
- **Einblendungen:** `Notify` (Meldung unten rechts, `SHOW_TRAY`) und `Tip` (Hinweis neben dem Text, `SHOW_TIP`) sind einzeln abschaltbar. Immer diese beiden Funktionen verwenden, nie direkt `TrayTip`/`ToolTip`. Fehlermeldungen (`DarkMsg`) erscheinen immer.
- **Darkmode:** `ApplyDark` (Hintergrund, dunkle Titelleiste per `DwmSetWindowAttribute` 20, `DarkMode_Explorer` für Schaltflächen, `DarkMode_CFD` für Auswahllisten), Checkboxen mit `-Theme`, damit die helle Schriftfarbe greift. `EnableDarkMenus` macht das Tray-Menü dunkel (uxtheme Ordinal 135/136). Statt `MsgBox` immer `DarkMsg(text, kind, owner)` verwenden. Grenzen: Die Tastenfelder (Hotkey-Control) bleiben hell, die Windows-Benachrichtigung unten rechts folgt dem Windows-Design.
- `DarkMsg` aus dem Einstellungsfenster bekommt das Fenster als Besitzer (`g.Hwnd`) und sperrt es solange, sonst erscheint die Meldung hinter dem «immer im Vordergrund»-Fenster.

## Ablauf der Korrektur
1. **Tastenkombination** → `RunCorrection(engine)` mit `"claude"` oder `"lt"`. Läuft schon eine Korrektur, wird der Aufruf ignoriert (`BUSY`).
   - **Word / Outlook** (`CorrectInWord`): COM-Zugriff auf die Markierung. Absätze werden in einem Aufruf korrigiert (Claude: Marker `<<<n>>>`, LanguageTool: `LT_CorrectParagraphs`). Ersetzt wird per `Range.Text` nur, wo sich etwas geändert hat. Aufzählungen und Absatzformate bleiben erhalten, ein Ctrl+Z macht alles rückgängig (UndoRecord).
   - **Alle anderen Programme** (`CorrectViaClipboard`): Text kopieren. Bei «HTML Format» in der Zwischenablage wird das HTML-Fragment korrigiert, Tags bleiben unverändert. Vor dem Einfügen werden `<p>`/`<div>` in `<br />` umgewandelt.
   - **Kein Einfügen ohne Änderung** (Vergleich mit `==`).
   - **Sicherheitsprüfung** (`SelectionUnchanged`): Vor dem Einfügen muss dasselbe Fenster aktiv und exakt derselbe Text markiert sein, sonst wird nichts eingefügt und der korrigierte Text bleibt in der Zwischenablage.
   - **Zwischenablage verifizieren:** Browser schreiben die Zwischenablage oft verzögert. Das hat einmal eine **leere** Zwischenablage eingefügt und die Markierung gelöscht. Deshalb 300 ms warten, bis zu 5 Versuche (`OpenClipboard`) und vor Ctrl+V prüfen (`ClipNorm`). **Diese Prüfung nicht entfernen.**
2. **Claude-Aufruf** (`CallClaude`): `claude.exe -p "<Prompt>" --model sonnet --effort low --tools "" --strict-mcp-config --setting-sources "" --no-session-persistence < in.txt > out.txt` in `%TEMP%\rs_claude`. Dauer etwa 4–5 s.
3. **Antwortformat und Fehlerzähler:** Der Prompt (`COUNT_HINT`) verlangt `<<<TEXT>>>` / korrigierter Text / `<<<ENDE>>>` / `<<<FEHLER:n>>>`. `ExtractCount` übernimmt **nur** den Text zwischen `<<<TEXT>>>` und `<<<ENDE>>>`, weil Claude einmal eine Erklärung der Korrekturen an den Text gehängt hat, die mit eingefügt wurde. Fehlen die Marker, wird die Antwort ganz verwendet. Bei LanguageTool wird die Anzahl angewendeter Korrekturen gezählt. `ShowCount` zeigt sie an.
4. **LanguageTool, nur lokal:**
   - `EnsureLTServer` prüft den Server und startet ihn bei Bedarf unsichtbar (`javaw -Xmx768m … org.languagetool.server.HTTPServer --port 8081`). Mit 512 MB ist er einmal abgestürzt, deshalb 768 MB.
   - **Aufwärmen** (`LTWarmUp`): Die erste Prüfung dauert 15–25 s (Wörterbücher). Deshalb wird nach dem Start asynchron eine Testprüfung geschickt. Danach ca. 1–2 s pro Prüfung.
   - **Immer `127.0.0.1` statt `localhost`.** Bei `localhost` versucht WinHttp zuerst IPv6, der Server hört nur auf IPv4, jede Abfrage hing bis zu 4 s.
   - `FindJava` liest zuerst `java.txt`. **Java 8 reicht nicht**, LanguageTool braucht Java 17+.
   - `LT_Check` schickt den LanguageTool-Code der Korrektursprache (`CORR_INFO[...][3]`, Französisch/Italienisch/Spanisch ohne Ländervariante: `fr`, `it`, `es`) und filtert: nur erster Vorschlag, «ß» → «ss» (nur bei de-CH), **keine Änderungen an Strichen und Pfeilen** (`- – — →`), Kategorien TYPOGRAPHY, STYLE, REDUNDANCY, COLLOQUIALISMS ignoriert, Wörter mit Ziffern oder mehreren Grossbuchstaben (LAT8, CX9020) bleiben.
   - Bekannte Schwäche: erster Vorschlag nicht immer richtig («heist» → «meist» statt «heisst»).

## Regeln im Prompt (`BuildPrompt`)
- Prompt auf Englisch, mit Sprache und Regel aus `CORR_INFO` (z. B. de-CH: ss statt Eszett). Nur ASCII und keine doppelten Anführungszeichen, weil er über die Kommandozeile geht
- Inhalt, Stil, Wortwahl und Sprache des Textes beibehalten
- **keine Binde-/Gedankenstriche hinzufügen** oder ersetzen
- nur den korrigierten Text ausgeben, ohne Erklärungen

## Bei Änderungen beachten
1. **Prüfen vor jedem Release**, sonst wird die Version auf keinem PC installiert:
   ```powershell
   $p = Start-Process "$env:LOCALAPPDATA\Programs\AutoHotkey\v2\AutoHotkey64.exe" -ArgumentList '/ErrorStdOut /validate "<Pfad>\Rechtschreibung.ahk"' -Wait -PassThru; $p.ExitCode
   ```
   (0 = ok)
2. `/validate` findet nur Syntaxfehler. **Zusätzlich ein echter Starttest** (Ausgabe muss leer sein):
   ```powershell
   $p = Start-Process "$env:LOCALAPPDATA\Programs\AutoHotkey\v2\AutoHotkey64.exe" -ArgumentList '/ErrorStdOut "<Pfad>\Rechtschreibung.ahk"' -PassThru -RedirectStandardError "$env:TEMP\rs_rt.txt"; Start-Sleep 6; Get-Content "$env:TEMP\rs_rt.txt"; Stop-Process -Id $p.Id
   ```
   Achtung: `#SingleInstance Force` beendet dabei die laufende Anwendung. Danach neu starten (siehe Punkt 6).
3. **Typische Fehlerquellen in AutoHotkey v2:**
   - Textvergleiche mit `=` / `!=` ignorieren Gross-/Kleinschreibung. Für Inhaltsvergleiche **immer `==` / `!==`**, sonst gehen Korrekturen wie «Dali» → «DALI» verloren.
   - Variablennamen unterscheiden nicht zwischen Gross- und Kleinschreibung. Eine lokale Variable `prompt` verdeckt die globale `PROMPT`.
   - COM-Collections nicht mit `for` durchlaufen, sondern mit `loop .Count` und `.Item(A_Index)`.
   - **Alle** globalen Variablen oben vor «Start» definieren, nie zwischen den Funktionen, sonst Fehler-Popup «global variable has not been assigned a value».
4. Prompt-Änderungen kurz testen:
   ```powershell
   cmd /c "`"$env:USERPROFILE\.local\bin\claude.exe`" -p `"<Prompt>`" --model sonnet --effort low < test.txt"
   ```
5. **Keine Tests, die per Send/SendText in fremde Fenster tippen.** Ein solcher Test hat einmal in ein falsches Fenster geschrieben.
6. **KI-Assistenten (z. B. Claude Code) dürfen die Anwendung nicht selbst starten oder neu starten.** Aus deren abgeschotteter Umgebung gestartet, erbt der LanguageTool-Server die Einschränkung und bricht ab («Invalid argument: connect», Unix-Domain-Socket). Den Benutzer bitten, die Anwendung über das Startmenü neu zu starten.
7. **Diese README bei jeder Änderung nachführen.** Ändert sich der Installationsablauf, auch `Einrichten.ps1` anpassen.
8. **Öffentliches Repository:** keine Firmendaten, Namen, persönlichen Pfade, Zugangsdaten oder Tokens committen.

## Datenschutz
- **Claude:** Der markierte Text wird zur Korrektur an Anthropic gesendet (Konto des jeweiligen Benutzers).
- **LanguageTool:** läuft ausschliesslich lokal (`127.0.0.1`), der Text verlässt den PC nicht.
