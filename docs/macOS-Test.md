# Rechtschreibung v2.1.5 auf dem Mac testen

Kurze Anleitung für einen einmaligen Test auf einem fremden Mac. Dauer etwa 20–30 Minuten.
Am Ende wird alles wieder entfernt, siehe Schritt 6. Auf dem Mac bleibt nichts zurück, was nicht gewünscht ist.

**Voraussetzungen:** Mac mit Apple-Chip (M1 oder neuer, ⌘ → «Über diesen Mac» → «Chip: Apple …»), macOS 13 oder neuer, Internet. Administratorrechte sind nicht nötig.

## 0. Vorab klären: Claude-Konto

Die Claude-Korrektur braucht die Claude Code CLI und ein **Claude-Abo** (Pro, Max oder Team). Ob der Kollege eines hat, ist offen, bitte vorher fragen. Drei Möglichkeiten:

| Fall | Vorgehen |
|---|---|
| Kollege hat ein Claude-Abo | Bei der Installation mit seinem Konto anmelden. |
| Kein Abo, du meldest dich mit deinem Konto an | Bei der Installation mit deinem Konto anmelden, nach dem Test **unbedingt abmelden** (Schritt 6). |
| Ohne Claude | Nur LanguageTool testen: Installation mit `RS_NO_CLAUDE=1` (siehe unten). Claude-Tests (T3, T4, T15–T22) entfallen. |

## 1. Installation

Programm **Terminal** öffnen (⌘ + Leertaste, «Terminal» tippen, Enter) und eine der Zeilen einfügen:

Mit Claude:
```bash
curl -fsSL https://github.com/saaeeem/rechtschreibung/releases/download/v2.1.5/Einrichten.sh | bash -s v2.1.5
```
Ohne Claude (im Assistenten nicht vorausgewählt):
```bash
curl -fsSL https://github.com/saaeeem/rechtschreibung/releases/download/v2.1.5/Einrichten.sh | RS_NO_CLAUDE=1 bash -s v2.1.5
```

Das Skript legt die App unter `~/Applications/Rechtschreibung.app` ab und öffnet das Fenster **«Einrichten»** (Assistent, neu in v2.1.3):
1. Zustand prüfen: Neben «Claude Code CLI» und «LanguageTool» steht, was schon vorhanden ist (z. B. «nicht installiert», «vorhanden, nicht angemeldet»).
2. Auswählen: Claude und/oder LanguageTool, «Beim Anmelden starten», Sprachen. «Weiter».
3. Fortschritt beobachten: Claude Code wird installiert, danach öffnet sich ein **Terminal-Fenster** für die Anmeldung (Browser). Der Assistent wartet, bis die Anmeldung erkannt wird («Anmeldung überspringen» ist möglich). LanguageTool lädt Java 17 und LanguageTool (ca. 300 MB) mit Fortschrittsbalken.
4. Zusammenfassung lesen, «Rechtschreibung starten». Danach öffnet sich das Einstellungsfenster für die Tastenkombinationen.

Bitte notieren, falls ein Schritt fehlschlägt (Text aus der Zusammenfassung und dem Protokollfeld).

**Gatekeeper:** Bei diesem Weg mit `curl` erscheint **keine** Warnung, weil die Datei kein Quarantäne-Merkmal bekommt.
Nur wenn die App stattdessen als Zip über den Browser geladen wurde, meldet macOS: «Rechtschreibung kann nicht geöffnet werden, da Apple nicht prüfen kann …». Dann so vorgehen:
1. Meldung mit «Fertig» schliessen.
2. **Systemeinstellungen → Datenschutz & Sicherheit**, ganz nach unten scrollen → bei «Rechtschreibung wurde blockiert» auf **«Trotzdem öffnen»** klicken, mit dem Passwort bestätigen.
3. Ab macOS 15 funktioniert der frühere Weg (Rechtsklick → Öffnen) nicht mehr.

Alternative im Terminal: `xattr -dr com.apple.quarantine ~/Applications/Rechtschreibung.app`

## 2. Berechtigung erteilen

Rechtschreibung braucht **Bedienungshilfen**, damit es Cmd+C und Cmd+V senden kann. Für die Tastenkombinationen selbst braucht es keine Berechtigung, auch nicht «Eingabeüberwachung».

1. Kurz nach dem Start erscheint die macOS-Abfrage «Rechtschreibung möchte diesen Computer über Bedienungshilfen steuern» und danach ein Hinweis der App. Auf **«Systemeinstellungen öffnen»** bzw. **«Ja»** klicken.
2. **Systemeinstellungen → Datenschutz & Sicherheit → Bedienungshilfen** → Schalter bei **Rechtschreibung** einschalten (Passwort oder Touch ID).
3. Steht Rechtschreibung nicht in der Liste: auf **+** klicken, `~/Applications/Rechtschreibung.app` wählen (im Dialog ⌘⇧G drücken, `~/Applications` eingeben).
4. Rechtschreibung einmal beenden (Symbol «R» oben in der Menüleiste → Beenden) und neu starten: `open ~/Applications/Rechtschreibung.app`

## 3. Einstellungen

Im Einstellungsfenster:
- Korrektursprache wählen, z. B. Deutsch (Schweiz).
- Tastenkombinationen: voreingestellt sind **Control+Option+Q** (Claude) und **Control+Option+W** (LanguageTool), angezeigt als ⌃⌥Q bzw. ⌃⌥W.
- LanguageTool wird nicht mehr hier installiert, sondern im Assistenten (Menüleiste «R» → «Komponenten verwalten …», Ziel `~/Library/Application Support/saaeeem-rechtschreibung/LanguageTool`).
- «Speichern».

## 4. Testliste

Testtext (absichtlich mit Fehlern): `Das ist ein Tset mit einigen Feler, die korigiert werden sollen.`

| Nr. | Test | Erwartetes Ergebnis | OK? |
|---|---|---|---|
| T1 | Nach dem Start oben in der Menüleiste nachsehen | Symbol «R» (blau) ist sichtbar, kein Symbol im Dock. Klick zeigt das Menü «Einstellungen …», «Komponenten verwalten …» und «Beenden» | |
| T2 | Maus über das Symbol halten | Tooltip mit `saaeeem-rechtschreibung_v2.1.5-2026` und den Tasten ⌃⌥Q / ⌃⌥W | |
| T3 | **TextEdit** (Format → In reinen Text umwandeln): Testtext einfügen, alles markieren (⌘A), **⌃⌥Q** | Hinweis «Claude: korrigiere …» neben dem Mauszeiger, nach einigen Sekunden ist der Text an derselben Stelle korrigiert. Der vorherige Inhalt der Zwischenablage ist danach wieder da | |
| T4 | Wie T3 in **Safari oder Chrome**, z. B. in einem Webmail- oder Google-Docs-Feld mit einem **fett** formatierten Wort | Text korrigiert, Fettschrift bleibt (falls nicht: notieren, ist kein Abbruchgrund) | |
| T5 | Wie T3, aber mit **⌃⌥W** (LanguageTool) | Beim ersten Mal «LanguageTool wird gestartet …» (bis 30 s), dann korrigiert | |
| T6 | **Word für Mac** (falls vorhanden): Satz markieren, ⌃⌥Q | Text korrigiert (in v2.1 über die Zwischenablage, Formatierung im Satz kann verloren gehen) | |
| T7 | **Outlook für Mac** (falls vorhanden): in einer neuen Mail markieren, ⌃⌥Q | wie T6 | |
| T8 | Text markieren, ⌃⌥Q drücken und **sofort** in ein anderes Fenster klicken | Meldung «Die Markierung hat sich geändert …», **nichts** wird eingefügt, der korrigierte Text liegt in der Zwischenablage | |
| T9 | Nichts markieren, ⌃⌥Q | Hinweis «Kein Text markiert», nichts passiert | |
| T10 | Text ohne Fehler markieren, ⌃⌥Q | «Keine Fehler gefunden», Text unverändert | |
| T11 | Einstellungen: Taste für Claude auf ⌃⌥E ändern, speichern, ⌃⌥E testen | funktioniert, ⌃⌥Q macht nichts mehr | |
| T12 | Rechtschreibung beenden, im Terminal `ls ~/Library/LaunchAgents/ch.saaeeem.rechtschreibung.plist` | Datei existiert (Autostart beim Anmelden) | |
| T13 | Bedienungshilfen für Rechtschreibung **ausschalten**, App neu starten, ⌃⌥Q | Hinweis, dass die Berechtigung fehlt, mit Angebot, die Einstellungen zu öffnen. Nichts wird geändert. Danach wieder einschalten | |
| T14 | Menüleiste «R» → «Komponenten verwalten …» | Assistent zeigt den aktuellen Zustand (z. B. «vorhanden, angemeldet», «installiert»). LanguageTool abwählen, «LanguageTool von diesem Mac entfernen» anhaken, «Weiter» → Ordner `LanguageTool` ist gelöscht, ⌃⌥W ist ausgeschaltet | |
| T15 | Einstellungen: **Testmodus** einschalten, speichern. Danach T3 und T9 wiederholen | Es erscheint keine Meldung und kein Hinweis. T3 korrigiert trotzdem. Tooltip zeigt «Testmodus: ⌃⌥A» | |
| T16 | Testmodus ein: in TextEdit `Was ist 6 mal 7? Nur die Zahl.` markieren, **⌃⌥A**, etwa 15 s warten, an einer leeren Stelle ⌘V | Nichts wird selbst eingefügt, ⌘V fügt die Lösung `42` ein | |
| T17 | Testmodus ein: ein Wort kopieren (⌘C), WLAN ausschalten, Text markieren, ⌃⌥A, bis zu 5 min warten (im Protokoll steht dann der Fehler), ⌘V | Keine Meldung, ⌘V fügt das vorher kopierte Wort ein. Danach WLAN wieder einschalten | |
| T18 | Testmodus ausschalten, speichern, Text markieren, ⌃⌥A | Keine Aufgabe an Claude (im Protokoll keine Zeile «Aufgabe kopiert»), Meldungen erscheinen wieder | |
| T19 | Testmodus wieder ein, Korrektursprache Deutsch (Schweiz): `Why is the sky blue? \S2` markieren (samt `\S2`), ⌃⌥A, etwa 15 s warten, ⌘V. Danach mit `\W50` | Antwort auf Deutsch, ca. 2 Sätze bzw. ca. 50 Wörter. (`\` auf der Schweizer Mac-Tastatur: ⌥⇧7) | |
| T20 | T16 wiederholen und auf den Mauszeiger achten. Danach in den Einstellungen «Grünes Kästchen …» ausschalten und nochmals | Beim ersten Mal erscheint 2 s lang ein kleines grünes Kästchen neben dem Mauszeiger, wenn die Lösung bereit ist. Ausgeschaltet erscheint nichts | |
| T21 | Testmodus ein: eine Frage am Bildschirm mit ⌃⇧⌘4 als Bildschirmfoto in die Zwischenablage aufnehmen, nichts markieren, ⌃⌥A, etwa 15 s warten, ⌘V | Die Antwort auf die Frage im Bild wird eingefügt. Nochmals, aber vorher `\W5` schreiben und nur das markieren: Antwort mit ca. 5 Wörtern | |
| T22 | Bildschirmfoto mit ⌃⇧⌘4 aufnehmen, dann T3 ausführen (normale Korrektur), danach in einer Mail oder Notiz ⌘V | Das Bildschirmfoto ist noch in der Zwischenablage | |

Bitte bei jedem Fehler kurz notieren: Testnummer, Programm, was passiert ist (ggf. Bildschirmfoto mit ⌘⇧4).

## 5. Protokoll auslesen und schicken

Das Protokoll enthält **keine Textinhalte**, nur Zeiten, Längen und Fehlermeldungen. Im Terminal:
```bash
cp ~/Library/Application\ Support/saaeeem-rechtschreibung/log.txt ~/Desktop/rechtschreibung-log.txt
```
Die Datei `rechtschreibung-log.txt` liegt danach auf dem Schreibtisch. Per Mail oder USB-Stick mitnehmen und mir mit den Notizen aus der Testliste geben.

Zusätzlich hilfreich (prüft die Bausteine der App, ohne Fenster):
```bash
~/Applications/Rechtschreibung.app/Contents/MacOS/Rechtschreibung --selftest
```
Die ausgegebene Zeile mitschicken.

## 6. Alles wieder entfernen

Im Terminal, Zeile für Zeile:
```bash
pkill -f Rechtschreibung.app/Contents/MacOS/Rechtschreibung
pkill -f languagetool-server.jar
rm -f ~/Library/LaunchAgents/ch.saaeeem.rechtschreibung.plist
rm -rf ~/Applications/Rechtschreibung.app
rm -rf ~/Library/Application\ Support/saaeeem-rechtschreibung
tccutil reset Accessibility ch.saaeeem.rechtschreibung
```
- Der letzte Befehl entfernt den Eintrag unter Bedienungshilfen. Falls er dort noch steht: **Systemeinstellungen → Datenschutz & Sicherheit → Bedienungshilfen** → Rechtschreibung markieren → **–**.
- Der Ordner `saaeeem-rechtschreibung` enthält auch LanguageTool und das dafür geladene Java. Systemweit wurde kein Java installiert.

**Claude Code CLI**, nur falls sie für den Test installiert wurde:
```bash
~/.local/bin/claude auth logout
rm -f ~/.local/bin/claude
rm -rf ~/.local/share/claude ~/.claude ~/.claude.json
```
Wurde mit **deinem** Konto angemeldet, ist `claude auth logout` Pflicht.
