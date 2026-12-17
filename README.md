# Rechtschreibung

Markierten Text in jedem Programm per Tastenkombination korrigieren und an gleicher Stelle ersetzen. Mehrere Sprachen, Oberfläche Deutsch oder Englisch, Darkmode. Windows und macOS (Apple Silicon, ab v2.1, **noch wenig getestet**). Linux folgt.

*Correct selected text in any program with a key combination. Several languages, interface in English or German, dark mode. Windows and macOS (Apple Silicon, since v2.1, **little tested so far**). Linux to follow.*

## Installation Windows

**PowerShell** öffnen (ohne Administratorrechte) und ausführen:

```powershell
irm https://github.com/saaeeem/rechtschreibung/releases/latest/download/Einrichten.ps1 | iex
```

Das Skript lädt `Rechtschreibung.exe` (Prüfsumme wird kontrolliert), legt sie lokal ab und öffnet das Fenster **«Einrichten»** (ab v2.1.3). Dort wählt man mit Häkchen aus, was eingerichtet wird. Bereits Installiertes wird erkannt und angezeigt (z. B. «Claude Code vorhanden, nicht angemeldet»):

| Auswahl | Hinweis |
|---|---|
| **Claude Code CLI** | beste Korrektur, braucht ein eigenes Claude-Abo (Pro/Max/Team), der Text geht an Anthropic. Nach der Installation öffnet sich die Anmeldung im Browser |
| **LanguageTool** | gratis, der Text bleibt auf dem PC. Lädt Java 17 (nur falls keines vorhanden, ohne Administratorrechte) und LanguageTool, zusammen ca. 300 MB |
| **Autostart**, **Startmenü-Eintrag** | «Mit Windows starten» und «Rechtschreibung - Einstellungen» im Startmenü |
| **Sprache der Oberfläche**, **Korrektursprache** | |

Mindestens Claude oder LanguageTool muss gewählt sein. Der Fortschritt (Download, Installation, Anmeldung) ist im Fenster sichtbar, am Schluss folgt eine Zusammenfassung, danach das Einstellungsfenster für die Tastenkombinationen. Mit `$env:RS_NO_CLAUDE = '1'` vor dem Befehl (im selben Fenster) ist Claude nicht vorausgewählt.

**Später nachinstallieren oder entfernen:** Tray-Symbol → **«Komponenten verwalten …»** (auch im Einstellungsfenster über «Komponenten …»).

**Einstellungen ändern:** Tray-Symbol (Doppelklick) oder Startmenü → «Rechtschreibung - Einstellungen».

**Deinstallieren:** Tray-Symbol → Beenden, dann `%LOCALAPPDATA%\Programs\Rechtschreibung`, `%APPDATA%\saaeeem-rechtschreibung` und die Verknüpfungen «Rechtschreibung» im Autostart (`shell:startup`) und im Startmenü löschen. Optional `%LOCALAPPDATA%\Programs\LanguageTool` (samt der dafür geladenen Java-Laufzeit).

## Installation macOS (Apple Silicon, ab v2.1)

> ⚠️ Die macOS-Version ist neu und erst wenig getestet. Rückmeldungen bitte über die [Issues](https://github.com/saaeeem/rechtschreibung/issues).

Im **Terminal** (ohne Administratorrechte) ausführen:

```bash
curl -fsSL https://github.com/saaeeem/rechtschreibung/releases/latest/download/Einrichten.sh | bash
```

Das Skript legt `Rechtschreibung.app` in `~/Applications` ab und öffnet das Fenster **«Einrichten»**, gleich wie unter Windows (Claude Code CLI, LanguageTool, Beim Anmelden starten, Sprachen; kein Startmenü). Claude nicht vorauswählen: `... | RS_NO_CLAUDE=1 bash`. Später: Menüleiste «R» → «Komponenten verwalten …».

- **Berechtigung:** Beim ersten Start fragt macOS nach **Bedienungshilfen**. Sie ist nötig, damit die App Cmd+C und Cmd+V senden kann: **Systemeinstellungen → Datenschutz & Sicherheit → Bedienungshilfen → Rechtschreibung** einschalten, danach die App einmal neu starten. Die Tastenkombinationen selbst brauchen keine Berechtigung (keine «Eingabeüberwachung»).
- **Gatekeeper:** Die App ist nicht von Apple signiert. Über `curl` installiert (wie oben) erscheint keine Warnung. Wurde das Zip über den Browser geladen: beim ersten Öffnen die Meldung schliessen, dann **Systemeinstellungen → Datenschutz & Sicherheit → «Trotzdem öffnen»**. Oder im Terminal: `xattr -dr com.apple.quarantine ~/Applications/Rechtschreibung.app`.
- **Nach einem Update** muss die Berechtigung Bedienungshilfen evtl. neu erteilt werden, weil macOS eine nicht signierte App nach dem Austausch nicht wiedererkennt (Eintrag in der Liste mit **–** entfernen und neu hinzufügen).
- **Word und Outlook für Mac:** in v2.1 über die Zwischenablage wie alle anderen Programme. Formatierung innerhalb des markierten Textes kann dort verloren gehen.
- **LanguageTool:** im Fenster «Einrichten» anhaken. Java 17 (Eclipse Temurin, falls keines vorhanden) und LanguageTool werden nach `~/Library/Application Support/saaeeem-rechtschreibung/LanguageTool` geladen, ohne Administratorrechte und ohne systemweites Java.
- **Anmeldung bei Claude:** öffnet sich in einem Terminal-Fenster (bzw. im Browser). Der Assistent wartet, bis sie erkannt wird, oder man überspringt sie.
- **Einstellungen ändern:** Symbol «R» in der Menüleiste → «Einstellungen …».
- **Deinstallieren:** Menüleiste → Beenden, dann im Terminal:
  ```bash
  rm -f ~/Library/LaunchAgents/ch.saaeeem.rechtschreibung.plist
  rm -rf ~/Applications/Rechtschreibung.app ~/Library/Application\ Support/saaeeem-rechtschreibung
  tccutil reset Accessibility ch.saaeeem.rechtschreibung
  ```

## Funktionen

| Engine | Standard-Taste Windows | Standard-Taste macOS | Qualität | Daten | Kosten |
|---|---|---|---|---|---|
| **Claude** (Claude Code CLI) | Ctrl+Alt+Q | Control+Option+Q (⌃⌥Q) | sehr gut, auch Grammatik und Satzbau | Text geht an Anthropic | eigenes Claude-Abo nötig (Pro/Max/Team) |
| **LanguageTool** (optional, lokal) | Ctrl+Alt+W | Control+Option+W (⌃⌥W) | einfacher: Regeln und Wörterbuch | **bleibt auf dem Gerät** | gratis |

- **Word und Outlook (Windows):** Korrektur direkt im Dokument. Nur die geänderten Wörter werden ersetzt, Formatierung (fett, kursiv, Links, Aufzählungen) und Zeilenumbrüche bleiben. Ein Ctrl+Z macht alles rückgängig.
- **Browser und Web-Editoren:** formatierter Text bleibt formatiert.
- **Alle anderen Programme:** über die Zwischenablage. Der vorherige Inhalt der Zwischenablage wird wiederhergestellt.
- Wurde während der Korrektur woanders geklickt, wird **nichts** eingefügt.

Im Einstellungsfenster wählbar:
- **Sprache der Oberfläche:** English (Standard) oder Deutsch
- **Korrektursprache:** Englisch (USA, Standard), Englisch (UK), Deutsch (Schweiz, mit «ss»), Deutsch (Deutschland), Deutsch (Österreich), Französisch (Schweiz), Französisch (Frankreich), Italienisch, Spanisch
- **Claude und LanguageTool** einzeln ein- oder ausschalten, je mit eigener Tastenkombination
- **Einblendungen** einzeln ausschalten: Meldungen unten rechts (Ergebnis und Fehlermeldungen) und Hinweise neben dem Text
- **Mit Windows starten** bzw. **Beim Anmelden starten** (macOS)
- **Testmodus** (ab v2.1.4, Standard aus): siehe unten
- **Vorabversion installieren …**: sucht die neuste Vorabversion (Pre-release) und installiert sie nach Rückfrage (nur die installierte Anwendung). Das automatische Update bleibt bei den normalen Versionen.
- **Neu starten**: beendet die Anwendung und startet sie neu.
- **Komponenten …**: öffnet den Assistenten «Einrichten» (Claude Code und LanguageTool nachinstallieren, LanguageTool entfernen, Startmenü-Eintrag)
- Alle Fenster im **Darkmode**

Versionen heissen `saaeeem-rechtschreibung_v<Nummer>-<Jahr>`, z. B. `saaeeem-rechtschreibung_v2.0-2026`. Die installierte Version steht im Einstellungsfenster und im Tooltip des Tray-Symbols. Updates kommen automatisch beim Start.

### Testmodus (ab v2.1.4)
Ein Häkchen im Einstellungsfenster, Standard aus. Ist er eingeschaltet:
- **Keine Meldungen und Hinweise**, auch keine Fehlermeldungen. Fehler stehen nur im Protokoll `log.txt`. Das gilt auch für die normale Korrektur: Wurde währenddessen woanders geklickt, wird ohne Hinweis nichts eingefügt, und der korrigierte Text liegt in der Zwischenablage.
- Sichtbar bleiben das Tray-Symbol (Tooltip mit «Testmodus», ✗ = Taste belegt), selbst geöffnete Fenster samt ihren Rückfragen und auf macOS die Frage nach «Bedienungshilfen» beim Start.
- **Zusätzliche Taste «Aufgabe an Claude»:** Ctrl+Alt+A, macOS Control+Option+A (⌃⌥A), änderbar. Der markierte Text geht als Aufgabe an Claude, die Lösung kommt **nur in die Zwischenablage** und wird mit Ctrl+V bzw. Cmd+V selbst eingefügt. Bei einem Fehler bleibt die Zwischenablage unverändert. Das dauert einige Sekunden bis höchstens 5 Minuten. Braucht Claude Code, auch wenn «Claude verwenden» ausgeschaltet ist.
- **Bilder** (ab v2.1.5): Ist statt Text ein Bild markiert, geht dieses als Aufgabe an Claude. Ist gar nichts markiert, wird ein Bild aus der Zwischenablage verwendet, z. B. ein Screenshot (Win+Shift+S, macOS Control+Shift+Cmd+4). **Achtung:** Liegt dort noch ein altes Bild, wird dieses gesendet. Bei Text und Bild zusammen geht nur der Text an Claude. Die Antwort ist immer Text.
- **Grünes Kästchen** (ab v2.1.5, mit eigenem Häkchen ausschaltbar): erscheint 2 Sekunden neben dem Mauszeiger, sobald die Lösung in der Zwischenablage liegt. Bei einem Fehler erscheint nichts.
- **Sprache und Länge der Lösung** (ab v2.1.5): Die Lösung kommt in der eingestellten **Korrektursprache**, ausser die Aufgabe verlangt ausdrücklich eine andere (z. B. «Übersetze ins Englische»). Die ungefähre Länge lässt sich in der Aufgabe angeben, an beliebiger Stelle und mitmarkiert: `\S2` = ca. 2 Sätze, `\W50` = ca. 50 Wörter (Zahl 1–9999, Gross- oder Kleinbuchstabe). Beispiel: `Was ist Strom? \S2`. Beides zusammen geht auch, ebenso die Schreibweisen `\2S`, `\W 50` und `/W50`. Kurze Vorgaben wie `\W5` trifft Claude nicht immer genau. Für ein **Bild**: Screenshot aufnehmen, irgendwo nur `\W5` schreiben und markieren, dann die Taste drücken.
- **Datenschutz:** Der markierte Text bzw. das Bild wird an Anthropic gesendet, ohne dass ein Hinweis erscheint.

## ⚠️ Haftungsausschluss

Dies ist ein privates Hobbyprojekt. Die Software wird **ohne jede Gewähr** zur Verfügung gestellt («as is»). Es gibt keine Garantie für Funktion, Richtigkeit der Korrekturen, Verfügbarkeit oder Support.

- Die Nutzung erfolgt **auf eigene Gefahr und eigene Verantwortung**.
- Für Schäden jeglicher Art, z. B. falsch korrigierte oder verlorene Texte, Datenverlust oder Probleme am PC, übernehme ich **keine Haftung**, soweit gesetzlich zulässig.
- Mit der Claude-Korrektur und mit «Aufgabe an Claude» wird der markierte Text an Anthropic übermittelt. Ob das für Ihre Inhalte zulässig ist (z. B. vertrauliche Geschäftsdaten), müssen Sie selbst bzw. Ihr Arbeitgeber beurteilen.
- Die Anwendung aktualisiert sich beim Start automatisch aus den Releases dieses Repositorys.
- Es besteht kein Zusammenhang mit Anthropic oder LanguageTool.

## Open Source

Der Code steht unter der [MIT-Lizenz](LICENSE): Alle dürfen ihn frei verwenden, verändern, weitergeben und in eigene Projekte übernehmen, auch kommerziell, ohne zu fragen. Einzige Bedingung: Der Lizenztext bleibt bei Kopien dabei.

**Fehler melden und Verbesserungen vorschlagen:**
- **[Issues](https://github.com/saaeeem/rechtschreibung/issues)**: Fehler melden oder konkrete Wünsche erfassen
- **[Discussions](https://github.com/saaeeem/rechtschreibung/discussions)**: Fragen, Ideen und Austausch
- **Pull Requests**: eigene Änderungen direkt vorschlagen

---

# Für Entwickler und KI-Assistenten

Version 2 ist ein Neuaufbau in **Python 3.12 + PySide6 (Qt)**. Version 1 (AutoHotkey) liegt im Git-Verlauf (Tag `v1.1`) und war die fachliche Vorlage. Die Brücke von v1 zu v2 (`legacy/Rechtschreibung.ahk`) wurde nach v2.1.2 entfernt, es laufen keine v1-Geräte mehr.

## Entwickeln und starten
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
cd src
..\.venv\Scripts\python.exe -m rechtschreibung --settings
```
Tests (reine Logik, ohne Fenster, Tastendruck oder Netzwerk), im Hauptordner: `.venv\Scripts\python.exe -m unittest discover -s tests`
Build: `.\build.ps1` → `dist\Rechtschreibung.exe` (eine Datei, ca. 50 MB).

macOS (auf einem Mac mit Apple-Chip, sonst nur über GitHub Actions):
```bash
python3.12 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt pyinstaller
cd src && ../.venv/bin/python -m rechtschreibung --settings
./build_mac.sh   # im Hauptordner -> dist/Rechtschreibung.app und dist/Rechtschreibung-macos.zip
```
Selbsttest der gebauten Anwendung, ohne Fenster und ohne Tastendruck: `Rechtschreibung --selftest` (läuft im Build auf beiden Systemen).

## Dateien
| Ort | Datei | Rolle |
|---|---|---|
| `src/rechtschreibung/` | `app.py` | Tray, Tastenkombinationen, Ablauf der Korrektur, Update, Autostart |
| | `correct.py` | Korrektur von Text, HTML oder Word-Absätzen mit Claude oder LanguageTool (läuft im Hintergrund-Thread) |
| | `claude.py` | Aufruf der Claude Code CLI, Prompt, Auswertung der Antwort |
| | `languagetool.py` | lokaler LanguageTool-Server (starten, aufwärmen, stoppen), Filter, Anwenden der Korrekturen |
| | `htmlclip.py` | HTML aus der Zwischenablage lesen und für das Einfügen aufbereiten |
| | `textdiff.py` | Unterschiede auf Wortebene (Word: nur geänderte Wörter ersetzen) |
| | `wizard.py` | **Einrichtungsassistent** (ab v2.1.3): Auswahl, Erkennen des Vorhandenen, Installation von Claude Code und LanguageTool im Hintergrund-Thread mit Fortschritt, Zusammenfassung. Siehe «Einrichten» unten |
| | `sysplat.py` | **Plattformwahl**: lädt `platform_win` oder `platform_mac`. Alle anderen Module importieren nur diesen (`from .sysplat import plat`). `REQUIRED` listet die Namen, die jeder Sonderteil haben muss |
| | `platform_win.py` | **Windows-Sonderteil**: RegisterHotKey, Tasten senden, aktives Programm, Word/Outlook (COM), Java-Prozesse, Verknüpfungen |
| | `platform_mac.py` | **macOS-Sonderteil**: Carbon RegisterEventHotKey, Cmd+C/V (Quartz), aktives Programm/Fenster, Bedienungshilfen, Java-Prozesse, LaunchAgent |
| | `ui.py`, `i18n.py`, `languages.py`, `config.py`, `paths.py`, `updater.py` | Oberfläche, Texte DE/EN (Abweichungen pro System als `<key>@macos`), Korrektursprachen, Einstellungen, Pfade pro System, Update |
| `src/run.py` | | Startpunkt für den Build |
| `tests/` | `test_logic.py` | Tests der reinen Logik (laufen auf Windows und macOS) |
| Repository | `build.ps1`, `build_mac.sh`, `.github/workflows/build.yml` | Build der .exe bzw. .app (lokal und GitHub Actions) |
| Repository | `Einrichten.ps1`, `Einrichten.sh` | Neuinstallation Windows bzw. macOS: lädt nur die Anwendung (vom neusten oder einem genannten Release, `RS_TAG` bzw. Argument) und startet sie mit `--setup` |
| Repository | `LanguageTool-Installieren.ps1`, `LanguageTool-Installieren.command` | Installation von LanguageTool **von Hand** (gleiches Ergebnis wie der Assistent). Ab v2.1.3 nicht mehr in die Anwendung eingebaut, nur noch im Release |
| `docs/` | `macOS-Test.md` | Testanleitung für einen Mac: Installation, Berechtigung, Testliste, Protokoll, Entfernen |
| `%LOCALAPPDATA%\Programs\Rechtschreibung\` | `Rechtschreibung.exe` | installierte Anwendung. `settings.ini` dort stammt von v1 und wird beim ersten Start übernommen |
| `%APPDATA%\saaeeem-rechtschreibung\` | `settings.json`, `log.txt` | Einstellungen **pro PC** und Protokoll (ohne Textinhalte). **Nie ins Repository** |
| `%LOCALAPPDATA%\Programs\LanguageTool\` | `languagetool-server.jar`, `java.txt`, `jre\` | lokaler LanguageTool-Server, `java.txt` = Pfad zu Java 17+, `jre\` = Temurin JRE 17, falls der Assistent eine laden musste |
| Autostart / Startmenü | `Rechtschreibung.lnk`, `Rechtschreibung - Einstellungen.lnk` | von der Anwendung selbst gesetzt (nur die installierte .exe) |
| macOS `~/Applications/` | `Rechtschreibung.app` | installierte Anwendung |
| macOS `~/Library/Application Support/saaeeem-rechtschreibung/` | `settings.json`, `log.txt`, `LanguageTool/` | Einstellungen, Protokoll, LanguageTool samt Java (`LanguageTool/jre`) |
| macOS `~/Library/LaunchAgents/` | `ch.saaeeem.rechtschreibung.plist` | Autostart, von der Anwendung selbst gesetzt (nur die installierte .app) |

## Plattformen
- Alles Systemspezifische steht in `platform_win.py` bzw. `platform_mac.py`, geladen über `sysplat.py`. Die übrigen Module sind plattformunabhängig und importieren nie direkt einen Sonderteil (ein Test prüft das).
- **Neues System (Linux, v2.2):** `platform_linux.py` mit allen Namen aus `sysplat.REQUIRED` anlegen, in `sysplat.py` eintragen, Pfade in `paths.py` (Linux-Zweige gibt es schon), Texte `<key>@linux` in `i18n.py`, Job im Workflow und Schlüssel `linux` in `update.json`.
- **macOS-Besonderheiten:**
  - In Qt steht auf dem Mac `Ctrl` für **Cmd** und `Meta` für **Control**. Gespeichert wird die Qt-Schreibweise (`Meta+Alt+Q` = Control+Option+Q), angezeigt wird `⌃⌥Q` (`ui.hk_label`).
  - Tastenkombinationen über Carbon `RegisterEventHotKey` (ohne Berechtigung). Der Buchstabe wird über die aktuelle Tastaturbelegung in den Tastencode übersetzt (`UCKeyTranslate`), damit z. B. Z/Y auf der Schweizer Tastatur stimmen.
  - Cmd+C/V über `CGEventPost` braucht **Bedienungshilfen**. Ohne Berechtigung wird nichts kopiert oder eingefügt: Die App meldet das und bietet an, die Systemeinstellungen zu öffnen.
  - Sicherheitsprüfung vor dem Einfügen: Fensternummer des vordersten Fensters (`CGWindowListCopyWindowInfo`) statt Fenster-Handle.
  - HTML der Zwischenablage hat auf dem Mac keine `StartFragment`-Marken: verwendet wird der Inhalt von `<body>` (`htmlclip.fragment_any`).
  - Word/Outlook für Mac: in v2.1 über die Zwischenablage. AppleScript für Word könnte Absätze direkt ersetzen, ist aber ohne Testgerät nicht zuverlässig umsetzbar, und das neue Outlook für Mac lässt sich beim Verfassen kaum per Skript steuern.
  - Menüleisten-App ohne Dock-Symbol (`LSUIElement` in `build_mac.sh`). Kein Startmenü-Eintrag.

## Einrichten (Assistent, ab v2.1.3)
- **Aufruf:** `Rechtschreibung --setup` (von `Einrichten.ps1/.sh`), beim ersten Start ohne `settings.json` und über das Tray-Menü «Komponenten verwalten …» bzw. den Knopf «Komponenten …» im Einstellungsfenster. Der Assistent läuft im selben Prozess wie die App (Sperrdatei `app.lock`): Ein zweiter Start mit `--setup` bei laufender App tut nichts, darum beenden die Einrichtungsskripte die laufende Version zuerst.
- **Seiten:** Auswahl (mit Zustand von Claude und LanguageTool, geprüft im Hintergrund) → Fortschritt (Schritte, Balken, Protokoll) → Zusammenfassung. Nach dem ersten Einrichten öffnet sich das Einstellungsfenster für die Tastenkombinationen. Die Sprache der Oberfläche wechselt im Assistenten sofort.
- **Schritte** (`wizard.plan_steps`, nur was fehlt): `claude_install` (offizielles `install.ps1` bzw. `install.sh` als Unterprozess ohne Fenster, Ausgabe im Protokoll; danach Benutzer-PATH ergänzen, nur Windows), `claude_login` (`claude auth login` sichtbar über `plat.run_in_terminal`, der Assistent fragt alle 3 s `claude auth status` ab, höchstens 10 min, überspringbar), `lt_install` (vorhandenes Java 17+ verwenden, sonst Temurin JRE 17 über die Adoptium-API nach `LanguageTool/jre`, dann `LanguageTool-stable.zip`, beides mit Fortschritt, dann `java.txt`), `lt_remove` (Server stoppen, `LanguageTool`-Ordner löschen), `apply` (Einstellungen speichern, Autostart/Startmenü).
- **Claude Code wird nie deinstalliert** (die CLI wird oft auch anderweitig genutzt). Abwählen heisst nur «nicht verwenden».
- Eine Engine wird nur aktiv, wenn sie nach der Installation auch bereit ist (`wizard.apply_choice`). Das Einstellungsfenster installiert nichts mehr selbst, sondern bietet den Assistenten an.
- **Windows:** Java nicht mehr über `winget` (Administrator-Abfrage), sondern wie auf dem Mac ohne Administratorrechte. Ein früher über `winget` installiertes Microsoft OpenJDK 17 wird weiter verwendet.
- **macOS:** gleicher Assistent, ohne Startmenü-Häkchen, mit Hinweis auf «Bedienungshilfen» in der Zusammenfassung. `open` gibt `RS_NO_CLAUDE` nur mit `--env` weiter (macOS 13+).
- **Abbrechen** beendet den laufenden Unterprozess bzw. Download, bereits Erledigtes bleibt.

## Ablauf der Korrektur
1. **Tastenkombination** (Windows `RegisterHotKey`, macOS `RegisterEventHotKey`, bei «belegt» alle 5 s neuer Versuch) → `App.on_hotkey`. Läuft schon eine Korrektur, wird der Aufruf ignoriert.
2. **Word / Outlook, nur Windows** (Programm des aktiven Fensters `winword.exe` / `outlook.exe`): Markierte Absätze über COM einsammeln, alle in einem Aufruf korrigieren (Claude: Marker `<<<n>>>`). Zeilenumbrüche innerhalb eines Absatzes (Word: `\v`) gehen als `\n` an Claude und zurück. Eingesetzt werden **nur die geänderten Wörter** (`textdiff.word_edits`, Positionen in UTF-16), sonst übernimmt Word die Formatierung des ersten Zeichens für den ganzen Absatz. Ein UndoRecord = ein Ctrl+Z. Absätze, die sich während der Korrektur geändert haben, bleiben unberührt.
3. **Alle anderen Programme:** Zwischenablage sichern, Ctrl+C (macOS Cmd+C), bei HTML in der Zwischenablage das Fragment korrigieren (Tags bleiben), sonst Text.
   - **Kein Einfügen ohne Änderung.**
   - **Sicherheitsprüfung:** Vor dem Einfügen muss dasselbe Fenster aktiv und exakt derselbe Text markiert sein, sonst wird nichts eingefügt und der korrigierte Text bleibt in der Zwischenablage.
   - **Zwischenablage verifizieren:** 300 ms warten, bis zu 5 Versuche, vor Ctrl+V prüfen. Browser schreiben die Zwischenablage verzögert. Das hat in v1 einmal eine leere Zwischenablage eingefügt. **Diese Prüfung nicht entfernen.**
   - HTML vor dem Einfügen: `<p>`/`<div>` werden zu `<br />`, ein `<br>` am Blockende fällt weg (sonst doppelte Leerzeilen aus Outlook/Gmail).
4. **Claude:** `claude -p "<Prompt>" --model sonnet --effort low --tools "" --strict-mcp-config --setting-sources "" --no-session-persistence`, Text über stdin. Antwortformat `<<<TEXT>>>` … `<<<ENDE>>>` `<<<FEHLER:n>>>`. Nur der Text zwischen den Markern wird verwendet, weil Claude sonst manchmal Erklärungen anhängt.
5. **LanguageTool, nur lokal** (`127.0.0.1:8081`, nie `localhost`, kein Proxy):
   - Server unsichtbar starten (`javaw -Xmx768m … HTTPServer --port 8081`, macOS `java -Djava.awt.headless=true …`), nach dem Start aufwärmen (erste Prüfung sonst 15–25 s).
   - Filter: nur erster Vorschlag, «ß» → «ss» bei de-CH, keine Änderungen an Strichen/Pfeilen, Kategorien TYPOGRAPHY/STYLE/REDUNDANCY/COLLOQUIALISMS ignoriert, Wörter mit Ziffern oder mehreren Grossbuchstaben bleiben.
   - Positionen von LanguageTool sind UTF-16 (Java), werden für Python umgerechnet.
   - Abwählen beendet den Server sofort, aber **nur** Java-Prozesse mit `languagetool-server.jar` in der Befehlszeile.
6. **Meldungen:** Ergebnis und Fehler erscheinen unten rechts (`App.notify` / `App.warn`, abschaltbar mit «Meldungen unten rechts»), Status neben dem Text (`show_tip`). Fehler stehen immer im Protokoll. Im Testmodus (`Settings.test_mode`) zeigen alle drei nichts an.
7. **«Aufgabe an Claude»** (Taste `task`, nur im Testmodus registriert, `config.active_hotkeys`): `App._start_task` kopiert die Markierung und stellt die Zwischenablage sofort wieder her, `correct.solve` nimmt Längenangaben aus der Aufgabe (`claude.split_length`, `\S2`/`\W50`, Pfade wie `C:\S2` und Einheiten wie `m/s2` bleiben; ist nur die Länge markiert, gilt sie für das Bild) und ruft Claude auf (`build_task_prompt` mit Korrektursprache und Länge, gleicher Aufruf wie oben, aber `--effort medium` und 300 s statt 120 s), `App._finish_task` setzt die Lösung mit `_set_clip` (geprüft, bis zu 5 Versuche) und zeigt danach das grüne Kästchen. Bilder: `correct.solve_image` → `claude.call_claude_image` schickt das PNG (höchstens 2000 px) als `stream-json` über stdin, ohne Temp-Datei und ohne Werkzeuge. `app.mime_copy` sichert Bilder der Zwischenablage über `imageData()`, weil `data()` dafür 0 Bytes liefert (bis v2.1.4 ging ein kopierter Screenshot bei jeder Korrektur verloren). Kästchen (`ui.DoneMark`, `Settings.show_done`, ohne Fokus und klickdurchlässig). Nie einfügen, bei Erfolg nie die alte Zwischenablage wiederherstellen. Word und Outlook laufen hier ebenfalls über die Zwischenablage. Standardtaste nicht E: Ctrl+Alt+E ist AltGr+E und damit «€» auf der Schweizer Tastatur.

## Update, Build und Veröffentlichung
- **Manifest `update.json`:** Die **einzige** Datei, von der installierte Versionen abhängen (`releases/latest/download/update.json`). Inhalt: `{"version": "v2.1", "assets": {"windows": {"file": "Rechtschreibung.exe", "sha256": "…"}, "macos": {"file": "Rechtschreibung-macos.zip", "sha256": "…"}}}`. Dateinamen, Paketierung oder neue Plattformen (`linux`) können sich ändern, ohne dass installierte Geräte keine Updates mehr finden. Nur Aufbau und Name von `update.json` nie ändern.
- **Update:** Nur die installierte Anwendung (Windows `%LOCALAPPDATA%\Programs\Rechtschreibung\Rechtschreibung.exe`, macOS `~/Applications/Rechtschreibung.app`) liest 20 s nach dem Start `update.json`. Ist die Version neuer als `APP_VERSION`, wird die Datei für das eigene System geladen und die **SHA-256-Prüfsumme** kontrolliert. Windows: laufende .exe in `Rechtschreibung.old.exe` umbenennen, neue an ihren Platz. macOS: Zip mit `ditto` entpacken, laufendes Paket in `Rechtschreibung.old.app` umbenennen, neues an seinen Platz. Danach Neustart. Offline oder bei Fehlern passiert still nichts.
- **Build:** GitHub Actions baut bei jedem Push auf `main` oder einen Arbeitszweig `dev-*` auf Windows und macOS (Apple Silicon), führt auf beiden die Tests und den Selbsttest der gebauten Anwendung aus (Artefakte beim Lauf, `Rechtschreibung-release` enthält alle Release-Dateien). Bei einem Tag `v*` entsteht ein **Release-Entwurf**. **Alle Release-Dateien erzeugt der Build** (`update.json` samt Prüfsummen, `Rechtschreibung.exe`, `Rechtschreibung-macos.zip`, `Einrichten.ps1`, `Einrichten.sh`, `LanguageTool-Installieren.ps1`, `LanguageTool-Installieren.command`). Von Hand wird nichts angehängt. Der Tag muss zu `APP_VERSION` passen.
- **Zweige:** `main` ist der aktuelle Stand. Grössere Arbeiten in einem Zweig `dev-<Version>` (z. B. `dev-2.2`), danach nach `main` übernehmen. Zweige nie wie einen Tag nennen (`v2.1`), sonst ist der Name für git mehrdeutig.
- **Versionsschema:** Name `saaeeem-rechtschreibung_v<Haupt>.<Neben>-<Jahr>`, Tag `v<Haupt>.<Neben>`, für kleine Korrekturen auch `v<Haupt>.<Neben>.<Fix>` (z. B. `v2.1.1`). `APP_VERSION` (und bei Jahreswechsel `APP_YEAR`) in `src/rechtschreibung/__init__.py` **vor jedem Release erhöhen**.
- **Veröffentlichen:** `APP_VERSION` erhöhen, pushen, Tag setzen, den Entwurf auf GitHub prüfen und **Publish release**. Ein Push allein verteilt nichts.
- **Rückgängig machen:** ein neues Release mit höherer Nummer und dem alten Stand veröffentlichen.
- **Vorabversion testen:** Ein als *Pre-release* veröffentlichtes Release zählt nicht als «latest». Installierte Geräte aktualisieren sich darauf nicht. Installieren lässt es sich im Einstellungsfenster mit **«Vorabversion installieren …»** (`updater.latest_prerelease`: GitHub-API `releases`, neuste Pre-release ohne Entwurf mit `update.json`, neuer als `APP_VERSION`, Tag muss zur Version in `update.json` passen, SHA-256 wie beim Update, dann Neustart mit `--updated`). Entwurf als Vorabversion veröffentlichen: `gh release edit v2.1.4 --draft=false --prerelease`. Die nächste normale Version muss eine **höhere** Nummer haben als die Vorabversion, sonst bleiben Geräte mit der Vorabversion hängen. Oder gezielt installieren: `curl -fsSL …/releases/download/v2.1/Einrichten.sh | bash -s v2.1`.
- **Signieren und Notarisieren (macOS, nicht eingerichtet):** Ohne Apple-Zertifikat ist die App nur ad hoc signiert. Folgen: Gatekeeper warnt beim Öffnen eines Browser-Downloads, und nach jedem Update muss Bedienungshilfen evtl. neu erteilt werden. Abhilfe: Apple Developer Program (ca. 99 USD pro Jahr), Zertifikat «Developer ID Application» und App-spezifisches Passwort als GitHub-Secrets, im Workflow `codesign --options runtime` + `xcrun notarytool submit --wait` + `stapler`. Aufwand ca. ein halber Tag. Danach keine Gatekeeper-Warnung, und die Berechtigung bleibt bei Updates erhalten.

## Bei Änderungen beachten
1. **Keine Tests, die per Tastendruck in fremde Fenster schreiben.** Ein solcher Test hat einmal in ein falsches Fenster geschrieben.
2. **KI-Assistenten dürfen die Anwendung nicht selbst als Dauerprozess starten.** Aus deren abgeschotteter Umgebung gestartet, bricht der LanguageTool-Server ab. Den Benutzer bitten, sie zu starten.
3. Neue Texte der Oberfläche immer in `i18n.py` in **beiden** Sprachen ergänzen.
4. COM, Fenster und Zwischenablage nur im Haupt-Thread verwenden. Im Hintergrund-Thread läuft nur die Korrektur.
5. **Diese README bei jeder Änderung nachführen.** Ändert sich die Installation, auch `Einrichten.ps1` und `Einrichten.sh` anpassen.
6. **Öffentliches Repository:** keine Firmendaten, Namen, persönlichen Pfade, Zugangsdaten oder Tokens committen.
7. Systemspezifisches nur in `platform_*.py` (über `sysplat`) bzw. als Zweig in `paths.py`. Windows darf sich durch Änderungen für andere Systeme nicht verändern.

## Datenschutz
- **Claude:** Der markierte Text wird zur Korrektur bzw. als Aufgabe («Aufgabe an Claude», Testmodus, dort auch Bilder aus der Markierung oder der Zwischenablage) an Anthropic gesendet (Konto des jeweiligen Benutzers).
- **LanguageTool:** läuft ausschliesslich lokal (`127.0.0.1`), der Text verlässt das Gerät nicht.
- Das Protokoll `log.txt` enthält keine Textinhalte, nur Längen, Zeiten und Fehlermeldungen.
