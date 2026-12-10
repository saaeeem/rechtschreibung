"""Texte der Oberflaeche in Deutsch und Englisch. Neue Texte immer in BEIDEN Sprachen ergaenzen.
Abweichende Texte fuer ein System stehen unter '<Schluessel>@macos' (spaeter '@linux') und ersetzen dort
den normalen Text, z. B. Cmd statt Ctrl."""

from .paths import SYSTEM

TEXTS = {
    "settings":      ("Einstellungen", "Settings"),
    "intro":         ("Markierten Text per Tastenkombination korrigieren.\nIn ein Tastenfeld klicken und die gewünschte Kombination drücken.",
                      "Correct selected text with a key combination.\nClick into a key field and press the desired combination."),
    "uiLang":        ("Sprache der Oberfläche", "Interface language"),
    "corrLang":      ("Korrektursprache", "Correction language"),
    "useClaude":     ("Claude verwenden (beste Qualität, Claude-Abo nötig)", "Use Claude (best quality, Claude subscription required)"),
    "claudeNotInstalled": ("Claude Code ist auf diesem PC nicht installiert. Claude bleibt deshalb ausgeschaltet.\n\nNachinstallieren in PowerShell:\nirm https://claude.ai/install.ps1 | iex\nDanach mit «claude auth login» anmelden und hier Claude wieder anhaken.",
                           "Claude Code is not installed on this PC, so Claude stays turned off.\n\nTo install it, run in PowerShell:\nirm https://claude.ai/install.ps1 | iex\nThen sign in with «claude auth login» and tick Claude here again."),
    "claudeNotInstalled@macos": ("Claude Code ist auf diesem Mac nicht installiert. Claude bleibt deshalb ausgeschaltet.\n\nNachinstallieren im Terminal:\ncurl -fsSL https://claude.ai/install.sh | bash\nDanach mit «claude auth login» anmelden und hier Claude wieder anhaken.",
                                 "Claude Code is not installed on this Mac, so Claude stays turned off.\n\nTo install it, run in Terminal:\ncurl -fsSL https://claude.ai/install.sh | bash\nThen sign in with «claude auth login» and tick Claude here again."),
    "useLt":         ("LanguageTool verwenden (gratis, lokal auf diesem PC)", "Use LanguageTool (free, runs locally on this PC)"),
    "hotkey":        ("Tastenkombination", "Key combination"),
    "ltInfo":        ("Benötigt Java 17 und LanguageTool (ca. 240 MB Download), belegt im Betrieb ca. 0,3–0,7 GB RAM.",
                      "Requires Java 17 and LanguageTool (approx. 240 MB download), uses approx. 0.3–0.7 GB RAM while running."),
    "notif":         ("Einblendungen", "Notifications"),
    "showTray":      ("Meldungen unten rechts (Windows-Benachrichtigung)", "Messages at the bottom right (system notification)"),
    "showTip":       ("Hinweise neben dem Text (Status und Ergebnis)", "Hints next to the text (status and result)"),
    "privacy":       ("Claude: Text wird an Anthropic gesendet. LanguageTool: Text bleibt auf diesem PC.\nTastenfeld leer lassen = Kombination deaktiviert.",
                      "Claude: text is sent to Anthropic. LanguageTool: text stays on this PC.\nLeave a key field empty to disable it."),
    "save":          ("Speichern", "Save"),
    "defaults":      ("Standardwerte", "Defaults"),
    "cancel":        ("Abbrechen", "Cancel"),
    "clear":         ("Leeren", "Clear"),
    "needOne":       ("Bitte mindestens eine Korrektur (Claude oder LanguageTool) mit Tastenkombination aktivieren.",
                      "Please enable at least one correction (Claude or LanguageTool) with a key combination."),
    "diffKeys":      ("Die beiden Tastenkombinationen müssen verschieden sein.", "The two key combinations must be different."),
    "needMod":       ("Bitte eine Kombination mit Ctrl oder Alt verwenden (z. B. Ctrl+Alt+Q), sonst wird die Taste beim normalen Schreiben ausgelöst: {0}",
                      "Please use a combination with Ctrl or Alt (e.g. Ctrl+Alt+Q), otherwise the key fires while typing normally: {0}"),
    "saved":         ("Einstellungen gespeichert", "Settings saved"),
    "hkFail":        ("Diese Tastenkombination(en) konnten nicht aktiviert werden (evtl. von einem anderen Programm belegt):\n{0}",
                      "These key combination(s) could not be activated (maybe used by another program):\n{0}"),
    "menuSettings":  ("Einstellungen …", "Settings …"),
    "menuExit":      ("Beenden", "Exit"),
    "notUsed":       ("(nicht verwendet)", "(not used)"),
    "language":      ("Sprache", "Language"),
    "correcting":    ("{0}: korrigiere …", "{0}: correcting …"),
    "noSel":         ("Kein Text markiert", "No text selected"),
    "engineErr":     ("{0} nicht erreichbar oder Fehler:\n{1}\n\nEs wurde nichts geändert.", "{0} not reachable or error:\n{1}\n\nNothing was changed."),
    "clipFail":      ("Die Zwischenablage konnte nicht zuverlässig gesetzt werden.\nEs wurde nichts eingefügt oder geändert. Bitte nochmals versuchen.",
                      "The clipboard could not be set reliably.\nNothing was pasted or changed. Please try again."),
    "selChanged":    ("Die Markierung hat sich während der Korrektur geändert (anderes Fenster oder andere Stelle angeklickt).\n\nEs wurde nichts eingefügt oder geändert.\nDer korrigierte Text liegt in der Zwischenablage: Text wieder markieren und Ctrl+V drücken.",
                      "The selection changed during the correction (another window or position was clicked).\n\nNothing was pasted or changed.\nThe corrected text is on the clipboard: select the text again and press Ctrl+V."),
    "cntDone":       ("Korrektur fertig", "Correction done"),
    "cntNone":       ("Keine Fehler gefunden", "No errors found"),
    "cntOne":        ("1 Fehler korrigiert", "1 error corrected"),
    "cntMany":       ("{0} Fehler korrigiert", "{0} errors corrected"),
    "claudeMissing": ("claude.exe nicht gefunden. Bitte Claude Code CLI installieren.", "claude.exe not found. Please install the Claude Code CLI."),
    "correctingP":   ("{0}: korrigiere {1} Absatz/Absätze …", "{0}: correcting {1} paragraph(s) …"),
    "wordFail":      ("Word-Korrektur fehlgeschlagen: {0}\nEs wird der normale Modus verwendet.",
                      "Word correction failed: {0}\nFalling back to normal mode."),
    "paraMismatch":  ("Antwort von Claude passte nicht zur Absatzanzahl – nichts geändert.",
                      "Claude's answer did not match the number of paragraphs – nothing changed."),
    "paraSkipped":   ("{0} Absatz/Absätze wurden während der Korrektur bearbeitet und deshalb nicht geändert.",
                      "{0} paragraph(s) were edited during the correction and were therefore not changed."),
    "ltMissing":     ("LanguageTool ist auf diesem PC nicht installiert (Java oder LanguageTool fehlt).\nIn den Einstellungen «LanguageTool verwenden» anhaken, dann wird es installiert.",
                      "LanguageTool is not installed on this PC (Java or LanguageTool missing).\nTick «Use LanguageTool» in the settings to install it."),
    "ltStarting":    ("LanguageTool wird gestartet …", "Starting LanguageTool …"),
    "ltNoStart":     ("Der lokale LanguageTool-Server startet nicht (Port {0}).", "The local LanguageTool server does not start (port {0})."),
    "ltAsk":         ("LanguageTool ist auf diesem PC noch nicht installiert.\n\nJetzt installieren?\n- Java 17 (Microsoft OpenJDK, Administrator-Abfrage)\n- LanguageTool von languagetool.org (ca. 240 MB)\n\nDie Installation läuft in einem eigenen Fenster.",
                      "LanguageTool is not installed on this PC yet.\n\nInstall now?\n- Java 17 (Microsoft OpenJDK, administrator prompt)\n- LanguageTool from languagetool.org (approx. 240 MB)\n\nThe installation runs in its own window."),
    "ltNoScript":    ("LanguageTool ist nicht installiert und das Installationsskript konnte nicht geladen werden.\nBesteht eine Internetverbindung? LanguageTool bleibt deaktiviert.",
                      "LanguageTool is not installed and the installation script could not be downloaded.\nIs there an internet connection? LanguageTool stays disabled."),
    "autostart":     ("Mit Windows starten", "Start with Windows"),
    "autostartDev":  ("(nur bei der installierten Version)", "(installed version only)"),
    "updOk":         ("Neue Version installiert: {0}", "New version installed: {0}"),
    "corrErr":       ("Fehler bei der Korrektur: {0}\nEs wurde nichts geändert.", "Error during correction: {0}\nNothing was changed."),
    "alreadyRunning": ("Rechtschreibung läuft bereits (Tray-Symbol).", "Rechtschreibung is already running (tray icon)."),
    "axNeeded":      ("Rechtschreibung braucht die Berechtigung «Bedienungshilfen», um markierten Text zu kopieren und einzufügen (Cmd+C / Cmd+V).\n\nSystemeinstellungen → Datenschutz & Sicherheit → Bedienungshilfen → «Rechtschreibung» einschalten. Falls es danach nicht geht: Rechtschreibung beenden und neu starten.\n\nEinstellungen jetzt öffnen?",
                      "Rechtschreibung needs the «Accessibility» permission to copy and paste the selected text (Cmd+C / Cmd+V).\n\nSystem Settings → Privacy & Security → Accessibility → turn on «Rechtschreibung». If it still does not work afterwards: quit Rechtschreibung and start it again.\n\nOpen the settings now?"),
    "axMissing":     ("Berechtigung «Bedienungshilfen» fehlt. Es wurde nichts geändert.", "«Accessibility» permission missing. Nothing was changed."),
}

# Abweichungen auf macOS (Cmd statt Ctrl, Mac statt PC, Menüleiste statt Tray)
TEXTS.update({
    "useLt@macos":       ("LanguageTool verwenden (gratis, lokal auf diesem Mac)", "Use LanguageTool (free, runs locally on this Mac)"),
    "showTray@macos":    ("Mitteilungen (oben rechts)", "Notifications (top right)"),
    "privacy@macos":     ("Claude: Text wird an Anthropic gesendet. LanguageTool: Text bleibt auf diesem Mac.\nTastenfeld leer lassen = Kombination deaktiviert.",
                          "Claude: text is sent to Anthropic. LanguageTool: text stays on this Mac.\nLeave a key field empty to disable it."),
    "needMod@macos":     ("Bitte eine Kombination mit Control, Option oder Cmd verwenden (z. B. Control+Option+Q), sonst wird die Taste beim normalen Schreiben ausgelöst: {0}",
                          "Please use a combination with Control, Option or Cmd (e.g. Control+Option+Q), otherwise the key fires while typing normally: {0}"),
    "selChanged@macos":  ("Die Markierung hat sich während der Korrektur geändert (anderes Fenster oder andere Stelle angeklickt).\n\nEs wurde nichts eingefügt oder geändert.\nDer korrigierte Text liegt in der Zwischenablage: Text wieder markieren und Cmd+V drücken.",
                          "The selection changed during the correction (another window or position was clicked).\n\nNothing was pasted or changed.\nThe corrected text is on the clipboard: select the text again and press Cmd+V."),
    "claudeMissing@macos": ("Claude Code CLI (claude) nicht gefunden. Bitte im Terminal installieren: curl -fsSL https://claude.ai/install.sh | bash",
                            "Claude Code CLI (claude) not found. Please install it in Terminal: curl -fsSL https://claude.ai/install.sh | bash"),
    "ltMissing@macos":   ("LanguageTool ist auf diesem Mac nicht installiert (Java oder LanguageTool fehlt).\nIn den Einstellungen «LanguageTool verwenden» anhaken, dann wird es installiert.",
                          "LanguageTool is not installed on this Mac (Java or LanguageTool missing).\nTick «Use LanguageTool» in the settings to install it."),
    "ltAsk@macos":       ("LanguageTool ist auf diesem Mac noch nicht installiert.\n\nJetzt installieren?\n- Java 17 (Eclipse Temurin, nur für LanguageTool, ohne Administratorrechte)\n- LanguageTool von languagetool.org (ca. 240 MB)\n\nDie Installation läuft im Terminal.",
                          "LanguageTool is not installed on this Mac yet.\n\nInstall now?\n- Java 17 (Eclipse Temurin, only for LanguageTool, no administrator rights)\n- LanguageTool from languagetool.org (approx. 240 MB)\n\nThe installation runs in Terminal."),
    "autostart@macos":   ("Beim Anmelden starten", "Start at login"),
    "alreadyRunning@macos": ("Rechtschreibung läuft bereits (Symbol in der Menüleiste).", "Rechtschreibung is already running (menu bar icon)."),
})

_lang = "en"


def set_lang(lang: str) -> None:
    global _lang
    _lang = "de" if lang == "de" else "en"


def tr(key: str, *args, system: str = SYSTEM) -> str:
    """Text in der gewaehlten Sprache; '<key>@<system>' ersetzt den normalen Text auf diesem System."""
    de, en = TEXTS.get(f"{key}@{system}") or TEXTS[key]
    return (de if _lang == "de" else en).format(*args)
