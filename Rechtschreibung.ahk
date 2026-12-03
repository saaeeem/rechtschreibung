#Requires AutoHotkey v2.0
#SingleInstance Force
; Rechtschreibkorrektur fuer markierten Text mit zwei Tastenkombinationen:
;  - Claude (Claude Code CLI, Abo, beste Qualitaet)
;  - LanguageTool (gratis, lokaler Server auf diesem PC)
; Quelle und Updates: https://github.com/saaeeem/rechtschreibung (Releases). Ohne Gewaehr, siehe LICENSE.
; Einstellungen (Sprache, Korrektursprache, Tastenkombinationen, Einblendungen): Tray-Menue,
; Startmenue-Verknuepfung oder Parameter /einstellungen.
; In Word/Outlook wird Absatz fuer Absatz direkt im Dokument ersetzt,
; damit Aufzaehlungen, Absatzformate und Layout erhalten bleiben.
; Ueberall sonst: kopieren -> korrigieren -> pruefen -> einfuegen.

; ---------- Version ----------
; Schema: saaeeem-rechtschreibung_v<Haupt>.<Neben>-<Jahr>. Bei jedem Release APP_VERSION erhoehen.
global APP_VERSION := "v1.1"
global APP_YEAR := "2026"
global APP_NAME := "saaeeem-rechtschreibung_" APP_VERSION "-" APP_YEAR
global APP_TITLE := "Rechtschreibung"

; ---------- Einstellungen (pro Geraet, lokal) ----------
global SETTINGS_FILE := EnvGet("LOCALAPPDATA") "\Programs\Rechtschreibung\settings.ini"
global DEFAULT_HK_CLAUDE := "^!q"
global DEFAULT_HK_LT := "^!w"
global UI_LANGS := ["en", "de"]                          ; Oberflaeche, Standard Englisch
global UI_LANG_NAMES := ["English", "Deutsch"]
; Korrektursprachen: Code -> [Name Deutsch, Name Englisch, LanguageTool-Code, Regel fuer Claude (ASCII, ohne Anfuehrungszeichen)]
global CORR_LANGS := ["en-US", "en-GB", "de-CH", "de-DE", "de-AT", "fr-CH", "fr-FR", "it-IT", "es-ES"]
global CORR_INFO := Map(
    "en-US", ["Englisch (USA)", "English (US)", "en-US", "American English spelling (e.g. color, organize)."],
    "en-GB", ["Englisch (Grossbritannien)", "English (UK)", "en-GB", "British English spelling (e.g. colour, organise)."],
    "de-CH", ["Deutsch (Schweiz)", "German (Switzerland)", "de-CH", "Swiss Standard German: always write ss instead of Eszett."],
    "de-DE", ["Deutsch (Deutschland)", "German (Germany)", "de-DE", "Standard German as used in Germany, with Eszett where required."],
    "de-AT", ["Deutsch (Österreich)", "German (Austria)", "de-AT", "Austrian Standard German, with Eszett where required; Austrian words such as Jaenner are correct."],
    "fr-CH", ["Französisch (Schweiz)", "French (Switzerland)", "fr", "Swiss French: septante, huitante and nonante are correct."],
    "fr-FR", ["Französisch (Frankreich)", "French (France)", "fr", "French as used in France."],
    "it-IT", ["Italienisch", "Italian", "it", "Standard Italian."],
    "es-ES", ["Spanisch", "Spanish", "es", "Standard Spanish (Spain)."])
global UI_LANG := "en", CORR_LANG := "en-US"
global CLAUDE_ACTIVE := true, LT_ACTIVE := false
global SHOW_TRAY := true                ; Meldungen unten rechts (Windows-Benachrichtigung)
global SHOW_TIP := true                 ; Hinweise neben dem Text (ToolTip)
global HK_CLAUDE := "", HK_LT := ""
global SETTINGS_GUI := ""

; ---------- LanguageTool ----------
; LanguageTool laeuft IMMER lokal (Wunsch des Benutzers: kein Text an externe Server).
; Installation: %LOCALAPPDATA%\Programs\LanguageTool (LanguageTool-Installieren.ps1), Java 17+ noetig.
global LT_PORT := 8081
; 127.0.0.1 statt "localhost": WinHttp versucht bei "localhost" zuerst IPv6 und haengt dann bis zum Timeout
global LT_URL := "http://127.0.0.1:" LT_PORT "/v2/check"
global LT_DIR := EnvGet("LOCALAPPDATA") "\Programs\LanguageTool"
global BUSY := false
global REGISTERED := []                 ; aktuell registrierte Tastenkombinationen

; ---------- Darstellung (Darkmode) ----------
global DARK_BG := "202020", DARK_TEXT := "E8E8E8", DARK_DIM := "9A9A9A"

; ---------- Update (GitHub-Releases) ----------
; Lokal (%LOCALAPPDATA%\Programs\Rechtschreibung) liegt immer nur 1 Version.
; Nur beim Start (verzoegert, damit das Netzwerk bereit ist):
;  1. Rechtschreibung.ahk vom neusten Release auf GitHub laden. Offline / Fehler -> still nichts tun.
;  2. Weicht sie von der lokalen Version ab: pruefen (/validate), lokal installieren, neu starten.
global RELEASE_URL := "https://github.com/saaeeem/rechtschreibung/releases/latest/download/"
global UPDATE_DELAY := 20000            ; ms nach dem Start

; ---------- Texte der Oberflaeche (Deutsch / Englisch) ----------
global TEXTS := Map(
    "settings",      ["Einstellungen", "Settings"],
    "intro",         ["Markierten Text per Tastenkombination korrigieren.`nIn ein Tastenfeld klicken und die gewünschte Kombination drücken.", "Correct selected text with a key combination.`nClick into a key field and press the desired combination."],
    "uiLang",        ["Sprache der Oberfläche:", "Interface language:"],
    "corrLang",      ["Korrektursprache:", "Correction language:"],
    "useClaude",     ["Claude verwenden (beste Qualität, Claude-Abo nötig)", "Use Claude (best quality, Claude subscription required)"],
    "claudeKey",     ["Tastenkombination Claude:", "Key combination Claude:"],
    "useLt",         ["LanguageTool verwenden (gratis, lokal auf diesem PC)", "Use LanguageTool (free, runs locally on this PC)"],
    "ltKey",         ["Tastenkombination LanguageTool:", "Key combination LanguageTool:"],
    "ltInfo",        ["Benötigt Java 17 und LanguageTool (ca. 240 MB Download), belegt im Betrieb ca. 0,3–0,7 GB RAM.", "Requires Java 17 and LanguageTool (approx. 240 MB download), uses approx. 0.3–0.7 GB RAM while running."],
    "notif",         ["Einblendungen:", "Notifications:"],
    "showTray",      ["Meldungen unten rechts (Windows-Benachrichtigung)", "Messages at the bottom right (Windows notification)"],
    "showTip",       ["Hinweise neben dem Text (Status und Ergebnis)", "Hints next to the text (status and result)"],
    "privacy",       ["Claude: Text wird an Anthropic gesendet. LanguageTool: Text bleibt auf diesem PC.`nTastenfeld leer lassen = Kombination deaktiviert.`nÄndern jederzeit über das Tray-Symbol oder das Startmenü.", "Claude: text is sent to Anthropic. LanguageTool: text stays on this PC.`nLeave a key field empty to disable it.`nChange anytime via the tray icon or the Start menu."],
    "save",          ["Speichern", "Save"],
    "defaults",      ["Standardwerte", "Defaults"],
    "cancel",        ["Abbrechen", "Cancel"],
    "yes",           ["Ja", "Yes"],
    "no",            ["Nein", "No"],
    "needOne",       ["Bitte mindestens eine Korrektur (Claude oder LanguageTool) mit Tastenkombination aktivieren.", "Please enable at least one correction (Claude or LanguageTool) with a key combination."],
    "diffKeys",      ["Die beiden Tastenkombinationen müssen verschieden sein.", "The two key combinations must be different."],
    "needMod",       ["Bitte eine Kombination mit Ctrl oder Alt verwenden (z. B. Ctrl+Alt+Q),`nsonst wird die Taste beim normalen Schreiben ausgelöst: {1}", "Please use a combination with Ctrl or Alt (e.g. Ctrl+Alt+Q),`notherwise the key fires while typing normally: {1}"],
    "ltNoScript",    ["LanguageTool ist nicht installiert und das Installationsskript konnte nicht geladen werden.`nBesteht eine Internetverbindung? LanguageTool bleibt deaktiviert.", "LanguageTool is not installed and the installation script could not be downloaded.`nIs there an internet connection? LanguageTool stays disabled."],
    "ltAsk",         ["LanguageTool ist auf diesem PC noch nicht installiert.`n`nJetzt installieren?`n- Java 17 (Microsoft OpenJDK, Administrator-Abfrage)`n- LanguageTool von languagetool.org (ca. 240 MB)`n`nDie Installation läuft in einem eigenen Fenster.", "LanguageTool is not installed on this PC yet.`n`nInstall now?`n- Java 17 (Microsoft OpenJDK, administrator prompt)`n- LanguageTool from languagetool.org (approx. 240 MB)`n`nThe installation runs in its own window."],
    "saved",         ["Einstellungen gespeichert", "Settings saved"],
    "hkFail",        ["Diese Tastenkombination(en) konnten nicht aktiviert werden:`n{1}", "These key combination(s) could not be activated:`n{1}"],
    "menuSettings",  ["Einstellungen …", "Settings …"],
    "menuExit",      ["Beenden", "Exit"],
    "off",           ["(aus)", "(off)"],
    "notUsed",       ["(nicht verwendet)", "(not used)"],
    "language",      ["Sprache", "Language"],
    "updBad",        ["Neue Version enthält Fehler – nicht installiert", "New version contains errors – not installed"],
    "updOk",         ["Neue Version installiert: {1}", "New version installed: {1}"],
    "wordFail",      ["Word-Korrektur fehlgeschlagen: {1}`nEs wird der normale Modus verwendet.", "Word correction failed: {1}`nFalling back to normal mode."],
    "corrErr",       ["Fehler bei der Korrektur: {1}`nEs wurde nichts geändert.", "Error during correction: {1}`nNothing was changed."],
    "correcting",    ["{1}: korrigiere …", "{1}: correcting …"],
    "correctingP",   ["{1}: korrigiere {2} Absatz/Absätze …", "{1}: correcting {2} paragraph(s) …"],
    "paraMismatch",  ["Antwort von Claude passte nicht zur Absatzanzahl – nichts geändert.", "Claude's answer did not match the number of paragraphs – nothing changed."],
    "noSel",         ["Kein Text markiert", "No text selected"],
    "engineErr",     ["{1} nicht erreichbar oder Fehler:`n{2}`n`nEs wurde nichts geändert.", "{1} not reachable or error:`n{2}`n`nNothing was changed."],
    "clipFail",      ["Die Zwischenablage konnte nicht zuverlässig gesetzt werden.`nEs wurde nichts eingefügt oder geändert. Bitte nochmals versuchen.", "The clipboard could not be set reliably.`nNothing was pasted or changed. Please try again."],
    "selChanged",    ["Die Markierung hat sich während der Korrektur geändert (anderes Fenster oder andere Stelle angeklickt).`n`nEs wurde nichts eingefügt oder geändert.`nDer korrigierte Text liegt in der Zwischenablage: Text wieder markieren und Ctrl+V drücken.", "The selection changed during the correction (another window or position was clicked).`n`nNothing was pasted or changed.`nThe corrected text is on the clipboard: select the text again and press Ctrl+V."],
    "cntDone",       ["Korrektur fertig", "Correction done"],
    "cntNone",       ["Keine Fehler gefunden", "No errors found"],
    "cntOne",        ["1 Fehler korrigiert", "1 error corrected"],
    "cntMany",       ["{1} Fehler korrigiert", "{1} errors corrected"],
    "claudeMissing", ["claude.exe nicht gefunden. Bitte Claude Code CLI installieren.", "claude.exe not found. Please install the Claude Code CLI."],
    "claudeFail",    ["Korrektur fehlgeschlagen (Exit {1}).`n{2}", "Correction failed (exit {1}).`n{2}"],
    "ltStatus",      ["LanguageTool antwortet mit Status {1}: {2}", "LanguageTool answered with status {1}: {2}"],
    "ltMissing",     ["LanguageTool ist auf diesem PC nicht installiert (Java oder LanguageTool fehlt).`nIn den Einstellungen «LanguageTool verwenden» anhaken, dann wird es installiert.", "LanguageTool is not installed on this PC (Java or LanguageTool missing).`nTick «Use LanguageTool» in the settings to install it."],
    "ltStarting",    ["LanguageTool wird gestartet …", "Starting LanguageTool …"],
    "ltNoStart",     ["Der lokale LanguageTool-Server startet nicht (Port {1}).", "The local LanguageTool server does not start (port {1})."])

; ---------- Start (MUSS nach allen globalen Variablen stehen) ----------
EnableDarkMenus()
LoadSettings()
RegisterHotkeys()
SetupTray()
SetTimer(CheckForUpdate, -UPDATE_DELAY)
if (LT_ACTIVE && HK_LT != "")
    SetTimer(() => EnsureLTServer(false), -2000)   ; LanguageTool-Server im Hintergrund vorwaermen
; Einstellungsfenster beim ersten Start (neue Installation) oder mit /einstellungen
if (!FileExist(SETTINGS_FILE) || HasArg("/einstellungen"))
    ShowSettings()

HasArg(name) {
    for a in A_Args
        if (a = name)
            return true
    return false
}

; Text in der Sprache der Oberflaeche, {1} {2} ... werden ersetzt
Tr(key, args*) {
    s := TEXTS[key][UI_LANG = "de" ? 1 : 2]
    for i, a in args
        s := StrReplace(s, "{" i "}", a)
    return s
}

; ====================================================================
; Update (GitHub-Releases, nur beim Start)
; ====================================================================
CheckForUpdate() {
    if (A_ScriptDir != EnvGet("LOCALAPPDATA") "\Programs\Rechtschreibung")
        return                           ; nur die installierte Kopie aktualisiert sich (nicht das Repository)
    try {
        tmp := A_Temp "\Rechtschreibung_update.ahk"
        if !DownloadFile(RELEASE_URL "Rechtschreibung.ahk", tmp)
            return                       ; offline / GitHub nicht erreichbar
        newCode := FileRead(tmp, "UTF-8")
        if !InStr(newCode, "#Requires AutoHotkey v2")
            return                       ; keine gueltige Skriptdatei (z. B. Fehlerseite)
        if (newCode == FileRead(A_ScriptFullPath, "UTF-8"))
            return                       ; bereits aktuell
        ; Neue Version pruefen - fehlerhafte Versionen werden nicht installiert
        if (RunWait('"' A_AhkPath '" /ErrorStdOut /validate "' tmp '"', , "Hide") != 0) {
            Notify(Tr("updBad"))
            return
        }
        ; Installationsskript fuer LanguageTool gleich mit aktualisieren (Fehler hier sind egal)
        if DownloadFile(RELEASE_URL "LanguageTool-Installieren.ps1", A_Temp "\rs_lt.ps1")
            try FileCopy(A_Temp "\rs_lt.ps1", A_ScriptDir "\LanguageTool-Installieren.ps1", 1)
        FileCopy(tmp, A_ScriptFullPath, 1)
        newName := RegExMatch(newCode, 'APP_VERSION := "([^"]+)"', &m) ? m[1] : ""
    } catch
        return
    Notify(Tr("updOk", newName))
    Sleep(1500)
    Reload()
}

; Laedt eine Datei per HTTPS (folgt Weiterleitungen). true bei Erfolg.
DownloadFile(url, path) {
    try {
        req := ComObject("WinHttp.WinHttpRequest.5.1")
        req.SetTimeouts(5000, 5000, 10000, 30000)
        req.Open("GET", url, false)
        req.Send()
        if (req.Status != 200)
            return false
        st := ComObject("ADODB.Stream")
        st.Type := 1                     ; binaer, damit UTF-8 unveraendert bleibt
        st.Open()
        st.Write(req.ResponseBody)
        st.SaveToFile(path, 2)
        st.Close()
        return true
    }
    return false
}

; ====================================================================
; Einstellungen, Tastenkombinationen, Tray
; ====================================================================
LoadSettings() {
    global HK_CLAUDE, HK_LT, LT_ACTIVE, CLAUDE_ACTIVE, UI_LANG, CORR_LANG, SHOW_TRAY, SHOW_TIP
    ; Bestehende Installationen (settings.ini ohne Sprache) bleiben bei Deutsch / de-CH,
    ; neue Installationen starten mit Englisch.
    existing := FileExist(SETTINGS_FILE) != ""
    HK_CLAUDE := IniRead(SETTINGS_FILE, "Tasten", "Claude", DEFAULT_HK_CLAUDE)
    HK_LT := IniRead(SETTINGS_FILE, "Tasten", "LanguageTool", DEFAULT_HK_LT)
    CLAUDE_ACTIVE := IniRead(SETTINGS_FILE, "Claude", "Aktiv", "1") = "1"
    LT_ACTIVE := IniRead(SETTINGS_FILE, "LanguageTool", "Aktiv", "0") = "1"
    UI_LANG := IniRead(SETTINGS_FILE, "Sprache", "Oberflaeche", existing ? "de" : "en")
    CORR_LANG := IniRead(SETTINGS_FILE, "Sprache", "Korrektur", existing ? "de-CH" : "en-US")
    if (UI_LANG != "de" && UI_LANG != "en")
        UI_LANG := "en"
    if !CORR_INFO.Has(CORR_LANG)
        CORR_LANG := "en-US"
    SHOW_TRAY := IniRead(SETTINGS_FILE, "Anzeige", "Benachrichtigung", "1") = "1"
    SHOW_TIP := IniRead(SETTINGS_FILE, "Anzeige", "Hinweis", "1") = "1"
}

LTInstalled() {
    Loop Files LT_DIR "\languagetool-server.jar", "R"
        return FindJava() != ""
    return false
}

; Installationsskript fuer LanguageTool: lokal neben diesem Skript, sonst vom neusten Release laden
LTInstallerPath() {
    p := A_ScriptDir "\LanguageTool-Installieren.ps1"
    if FileExist(p)
        return p
    tmp := A_Temp "\LanguageTool-Installieren.ps1"
    return DownloadFile(RELEASE_URL "LanguageTool-Installieren.ps1", tmp) ? tmp : ""
}

CorrLangName(code) => CORR_INFO[code][UI_LANG = "de" ? 1 : 2]

RegisterHotkeys() {
    global REGISTERED
    for k in REGISTERED
        try Hotkey(k, "Off")
    REGISTERED := []
    errors := ""
    if (CLAUDE_ACTIVE && HK_CLAUDE != "") {
        try {
            Hotkey(HK_CLAUDE, (*) => RunCorrection("claude"), "On")
            REGISTERED.Push(HK_CLAUDE)
        } catch
            errors .= "Claude: " HotkeyText(HK_CLAUDE) "`n"
    }
    if (LT_ACTIVE && HK_LT != "") {
        try {
            Hotkey(HK_LT, (*) => RunCorrection("lt"), "On")
            REGISTERED.Push(HK_LT)
        } catch
            errors .= "LanguageTool: " HotkeyText(HK_LT) "`n"
    }
    if (errors != "")
        DarkMsg(Tr("hkFail", errors), "warn")
    A_IconTip := APP_NAME "`nClaude: " (CLAUDE_ACTIVE ? HotkeyText(HK_CLAUDE) : Tr("notUsed"))
        . "`nLanguageTool: " (LT_ACTIVE ? HotkeyText(HK_LT) : Tr("notUsed"))
        . "`n" Tr("language") ": " CORR_LANG
}

; "^!q" -> "Ctrl+Alt+Q"
HotkeyText(hk) {
    if (hk = "")
        return Tr("off")
    s := ""
    loop parse hk {
        c := A_LoopField
        if (c = "^")
            s .= "Ctrl+"
        else if (c = "!")
            s .= "Alt+"
        else if (c = "+")
            s .= "Shift+"
        else if (c = "#")
            s .= "Win+"
        else {
            s .= StrUpper(SubStr(hk, A_Index))
            break
        }
    }
    return s
}

SetupTray() {
    A_TrayMenu.Delete()
    A_TrayMenu.Add(Tr("menuSettings"), (*) => ShowSettings())
    A_TrayMenu.Add()
    A_TrayMenu.Add(Tr("menuExit"), (*) => ExitApp())
    A_TrayMenu.Default := Tr("menuSettings")
}

ShowSettings() {
    global SETTINGS_GUI
    if IsObject(SETTINGS_GUI) {
        try {
            SETTINGS_GUI.Show()
            return
        }
    }
    g := Gui("+AlwaysOnTop -MinimizeBox", APP_TITLE " – " Tr("settings"))
    SETTINGS_GUI := g
    g.SetFont("s10 c" DARK_TEXT, "Segoe UI")
    g.Add("Text", "w440", Tr("intro"))

    ; Sprachen
    g.Add("Text", "y+14 w210", Tr("uiLang"))
    g.Add("Text", "x+10 yp w220", Tr("corrLang"))
    uiIdx := 1, corrIdx := 1, corrNames := []
    for i, c in UI_LANGS
        if (c = UI_LANG)
            uiIdx := i
    for i, c in CORR_LANGS {
        corrNames.Push(CorrLangName(c))
        if (c = CORR_LANG)
            corrIdx := i
    }
    ddUi := g.Add("DropDownList", "xm y+4 w210 Choose" uiIdx, UI_LANG_NAMES)
    ddCorr := g.Add("DropDownList", "x+10 yp w220 Choose" corrIdx, corrNames)

    ; Claude
    cbCl := g.Add("Checkbox", "xm y+18 w440 -Theme" (CLAUDE_ACTIVE ? " Checked" : ""), Tr("useClaude"))
    hcLabel := g.Add("Text", "xp+22 y+6 w400", Tr("claudeKey"))
    hc := g.Add("Hotkey", "w200", HK_CLAUDE)

    ; LanguageTool
    cbLt := g.Add("Checkbox", "xm y+14 w440 -Theme" (LT_ACTIVE ? " Checked" : ""), Tr("useLt"))
    hlLabel := g.Add("Text", "xp+22 y+6 w400", Tr("ltKey"))
    hl := g.Add("Hotkey", "w200", HK_LT)
    g.SetFont("s8 c" DARK_DIM)
    g.Add("Text", "w400", Tr("ltInfo"))

    ; Einblendungen
    g.SetFont("s10 c" DARK_TEXT)
    g.Add("Text", "xm y+16 w440", Tr("notif"))
    cbTray := g.Add("Checkbox", "xp+22 y+6 w420 -Theme" (SHOW_TRAY ? " Checked" : ""), Tr("showTray"))
    cbTip := g.Add("Checkbox", "y+6 w420 -Theme" (SHOW_TIP ? " Checked" : ""), Tr("showTip"))

    g.SetFont("s8 c" DARK_DIM)
    g.Add("Text", "xm y+16 w440", Tr("privacy"))
    g.Add("Text", "xm y+8 w440", APP_NAME)
    g.SetFont("s10 c" DARK_TEXT)
    btnOk := g.Add("Button", "xm y+14 w110 Default", Tr("save"))
    btnReset := g.Add("Button", "x+10 w140", Tr("defaults"))
    btnCancel := g.Add("Button", "x+10 w110", Tr("cancel"))

    UpdateControls(*) {
        hc.Enabled := cbCl.Value, hcLabel.Enabled := cbCl.Value
        hl.Enabled := cbLt.Value, hlLabel.Enabled := cbLt.Value
    }
    CloseGui(*) {
        global SETTINGS_GUI
        SETTINGS_GUI := ""
        g.Destroy()
    }
    UpdateControls()
    cbCl.OnEvent("Click", UpdateControls)
    cbLt.OnEvent("Click", UpdateControls)
    btnReset.OnEvent("Click", (*) => (hc.Value := DEFAULT_HK_CLAUDE, hl.Value := DEFAULT_HK_LT))
    btnCancel.OnEvent("Click", CloseGui)
    g.OnEvent("Close", CloseGui)
    g.OnEvent("Escape", CloseGui)
    btnOk.OnEvent("Click", SaveSettings)
    ApplyDark(g)
    g.Show()

    SaveSettings(*) {
        global HK_CLAUDE, HK_LT, LT_ACTIVE, CLAUDE_ACTIVE, UI_LANG, CORR_LANG, SHOW_TRAY, SHOW_TIP
        useCl := cbCl.Value = 1, useLt := cbLt.Value = 1
        c := hc.Value, l := hl.Value
        if (!(useCl && c != "") && !(useLt && l != "")) {
            DarkMsg(Tr("needOne"), "warn", g.Hwnd)
            return
        }
        if (useCl && useLt && c != "" && c = l) {
            DarkMsg(Tr("diffKeys"), "warn", g.Hwnd)
            return
        }
        keys := []
        if useCl
            keys.Push(c)
        if useLt
            keys.Push(l)
        for k in keys
            if (k != "" && !RegExMatch(k, "[\^!#]")) {
                DarkMsg(Tr("needMod", HotkeyText(k)), "warn", g.Hwnd)
                return
            }
        ; LanguageTool gewaehlt, aber nicht installiert -> nach Rueckfrage installieren
        if (useLt && !LTInstalled()) {
            inst := LTInstallerPath()
            if (inst = "") {
                DarkMsg(Tr("ltNoScript"), "warn", g.Hwnd)
                useLt := false
            } else if (DarkMsg(Tr("ltAsk"), "yesno", g.Hwnd) = "Yes") {
                Run('powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' inst '"')
            } else {
                useLt := false
            }
            if (!useLt && !(useCl && c != "")) {
                DarkMsg(Tr("needOne"), "warn", g.Hwnd)
                cbLt.Value := 0, UpdateControls()
                return
            }
        }
        newUi := UI_LANGS[ddUi.Value], newCorr := CORR_LANGS[ddCorr.Value]
        DirCreate(EnvGet("LOCALAPPDATA") "\Programs\Rechtschreibung")
        IniWrite(c, SETTINGS_FILE, "Tasten", "Claude")
        IniWrite(l, SETTINGS_FILE, "Tasten", "LanguageTool")
        IniWrite(useCl ? "1" : "0", SETTINGS_FILE, "Claude", "Aktiv")
        IniWrite(useLt ? "1" : "0", SETTINGS_FILE, "LanguageTool", "Aktiv")
        IniWrite(newUi, SETTINGS_FILE, "Sprache", "Oberflaeche")
        IniWrite(newCorr, SETTINGS_FILE, "Sprache", "Korrektur")
        IniWrite(cbTray.Value ? "1" : "0", SETTINGS_FILE, "Anzeige", "Benachrichtigung")
        IniWrite(cbTip.Value ? "1" : "0", SETTINGS_FILE, "Anzeige", "Hinweis")
        HK_CLAUDE := c, HK_LT := l, CLAUDE_ACTIVE := useCl, LT_ACTIVE := useLt
        UI_LANG := newUi, CORR_LANG := newCorr
        SHOW_TRAY := cbTray.Value = 1, SHOW_TIP := cbTip.Value = 1
        SetupTray()                           ; Menue in der gewaehlten Sprache
        RegisterHotkeys()
        if (useLt && l != "")
            SetTimer(() => EnsureLTServer(false), -500)
        else
            StopLTServer()                    ; LanguageTool abgewaehlt -> RAM sofort freigeben
        CloseGui()
        Notify("Claude: " (useCl ? HotkeyText(c) : Tr("notUsed")) "`nLanguageTool: " (useLt ? HotkeyText(l) : Tr("notUsed"))
            . "`n" Tr("language") ": " CorrLangName(newCorr), Tr("saved"))
    }
}

; ====================================================================
; Einblendungen und Darkmode
; ====================================================================
; Meldung unten rechts (Windows-Benachrichtigung), abschaltbar
Notify(msg, title := "") {
    if SHOW_TRAY
        TrayTip(msg, title = "" ? APP_TITLE : title)
}

; Hinweis neben dem Text (ToolTip), abschaltbar. Tip() ohne Text blendet immer aus.
Tip(msg := "") {
    if (msg = "") {
        ToolTip()
        return
    }
    if !SHOW_TIP
        return
    hwnd := ToolTip(msg)
    if hwnd
        try DllCall("uxtheme\SetWindowTheme", "Ptr", hwnd, "Str", "DarkMode_Explorer", "Ptr", 0)
}

; Dunkles Kontextmenue (Tray) fuer die ganze Anwendung (Windows 10 1903+ / 11)
EnableDarkMenus() {
    try {
        h := DllCall("LoadLibrary", "Str", "uxtheme", "Ptr")
        DllCall(DllCall("GetProcAddress", "Ptr", h, "Ptr", 135, "Ptr"), "Int", 2)   ; SetPreferredAppMode(ForceDark)
        DllCall(DllCall("GetProcAddress", "Ptr", h, "Ptr", 136, "Ptr"))             ; FlushMenuThemes
    }
}

; Fenster dunkel darstellen: Hintergrund, Titelleiste, Schaltflaechen, Auswahllisten
ApplyDark(g) {
    g.BackColor := DARK_BG
    try DllCall("dwmapi\DwmSetWindowAttribute", "Ptr", g.Hwnd, "Int", 20, "Int*", 1, "Int", 4)
    for hwnd, ctl in g {
        theme := (ctl.Type = "Button") ? "DarkMode_Explorer" : (ctl.Type = "DDL") ? "DarkMode_CFD" : ""
        if (theme != "")
            try DllCall("uxtheme\SetWindowTheme", "Ptr", hwnd, "Str", theme, "Ptr", 0)
    }
}

; Dunkle Meldung statt MsgBox. kind: "info", "warn", "error", "yesno". Rueckgabe "OK", "Yes" oder "No".
DarkMsg(text, kind := "info", owner := 0) {
    result := (kind = "yesno") ? "No" : "OK"
    d := Gui("+AlwaysOnTop -MinimizeBox -MaximizeBox" (owner ? " +Owner" owner : ""), APP_TITLE)
    d.SetFont("s10 c" DARK_TEXT, "Segoe UI")
    mark := (kind = "error") ? "✖  " : (kind = "warn") ? "⚠  " : ""
    d.Add("Text", "w440", mark text)
    if (kind = "yesno") {
        b1 := d.Add("Button", "xm y+16 w100 Default", Tr("yes"))
        b2 := d.Add("Button", "x+10 w100", Tr("no"))
        b1.OnEvent("Click", (*) => (result := "Yes", d.Destroy()))
        b2.OnEvent("Click", (*) => (result := "No", d.Destroy()))
    } else {
        b1 := d.Add("Button", "xm y+16 w100 Default", "OK")
        b1.OnEvent("Click", (*) => d.Destroy())
    }
    d.OnEvent("Close", (*) => d.Destroy())
    d.OnEvent("Escape", (*) => d.Destroy())
    ApplyDark(d)
    hwnd := d.Hwnd
    if owner
        try WinSetEnabled(0, "ahk_id " owner)
    d.Show("AutoSize Center")
    WinWaitClose("ahk_id " hwnd)
    if owner {
        try WinSetEnabled(1, "ahk_id " owner)
        try WinActivate("ahk_id " owner)
    }
    return result
}

; ====================================================================
; Korrektur
; ====================================================================
; Prompt fuer Claude in der gewaehlten Korrektursprache (nur ASCII, keine doppelten Anfuehrungszeichen: Kommandozeile)
BuildPrompt() {
    info := CORR_INFO[CORR_LANG]
    return "Correct spelling, grammar and punctuation of the text. Language: " info[2] " (" CORR_LANG "). " info[4] " "
        . "Keep content, style, wording and the language of the text. "
        . "Do not add hyphens, dashes or long dashes that are not in the original (e.g. 4G Router stays 4G Router), "
        . "and do not replace existing dashes with other dash characters. "
        . "Output only the corrected text, no comments, no explanation of the corrections, no quotation marks."
}

COUNT_HINT() {
    return " Answer format: first line <<<TEXT>>>, then only the corrected text, then a separate line <<<ENDE>>>, "
        . "then a separate line <<<FEHLER:n>>> where n is the number of corrected errors. Nothing else, no explanations."
}

RunCorrection(engine) {
    global BUSY
    if BUSY
        return
    BUSY := true
    try {
        done := false
        if WinActive("ahk_exe WINWORD.EXE") || WinActive("ahk_exe OUTLOOK.EXE") {
            try {
                done := CorrectInWord(engine)
            } catch as e {
                DarkMsg(Tr("wordFail", e.Message), "warn")
            }
        }
        if !done
            CorrectViaClipboard(engine)
    } catch as e {
        Tip()
        DarkMsg(Tr("corrErr", e.Message), "error")
    }
    BUSY := false
}

EngineName(engine) => (engine = "lt") ? "LanguageTool" : "Claude"

; ---------- Word / Outlook: direkt im Dokument ----------
CorrectInWord(engine) {
    if WinActive("ahk_exe WINWORD.EXE") {
        sel := ComObjActive("Word.Application").Selection
    } else {
        ol := ComObjActive("Outlook.Application")
        doc := ""
        try doc := ol.ActiveInlineResponseWordEditor   ; nicht immer vorhanden
        if !IsObject(doc)
            try doc := ol.ActiveExplorer.ActiveInlineResponseWordEditor
        if !IsObject(doc)
            try doc := ol.ActiveInspector.WordEditor
        if !IsObject(doc)
            return false
        sel := doc.Windows.Item(1).Selection
    }
    if (sel.Start = sel.End)
        return false

    ; Bereiche sammeln: ganze Absaetze (ohne Absatzzeichen) bzw. die Teilmarkierung
    ranges := []
    if (sel.Paragraphs.Count = 1) {
        ranges.Push(TrimRange(sel.Range.Duplicate))
    } else {
        paras := sel.Paragraphs
        loop paras.Count
            ranges.Push(TrimRange(paras.Item(A_Index).Range.Duplicate))
    }

    texts := [], idx := []
    for i, r in ranges {
        t := r.Text
        if (Trim(t) != "")
            texts.Push(t), idx.Push(i)
    }
    if (texts.Length = 0)
        return true

    Tip(Tr("correctingP", EngineName(engine), texts.Length))
    if (engine = "lt") {
        results := LT_CorrectParagraphs(texts, &count)
        Tip()
        if !IsObject(results)
            return true
    } else {
        ; Alle Absaetze in einem Aufruf, mit Markern getrennt
        input := ""
        for i, t in texts
            input .= "<<<" i ">>>`n" t "`n"
        wPrompt := BuildPrompt() . " The text consists of sections starting with <<<n>>>. Correct each section separately, "
            . "keep all markers <<<n>>> unchanged in the same order and do not merge sections." . COUNT_HINT()
        out := CallClaude(input, wPrompt)
        Tip()
        if (out = "")
            return true
        count := ExtractCount(&out)

        ; Antwort zerlegen
        results := Map()
        pos := 1
        while RegExMatch(out, "s)<<<(\d+)>>>\R?(.*?)(?=\R?<<<\d+>>>|$)", &m, pos) {
            results[Integer(m[1])] := RTrim(m[2], "`r`n")
            pos := m.Pos + m.Len
        }
        if (results.Count != texts.Length) {
            DarkMsg(Tr("paraMismatch"), "warn")
            return true
        }
    }

    app := sel.Application
    try app.UndoRecord.StartCustomRecord("Rechtschreibung")
    loop texts.Length {
        n := A_Index
        new := StrReplace(StrReplace(results[n], "`r`n", "`v"), "`n", "`v")  ; Zeilenumbruch innerhalb Absatz
        if (new !== texts[n] && new != "")      ; !== beachtet Gross-/Kleinschreibung
            ranges[idx[n]].Text := new
    }
    try app.UndoRecord.EndCustomRecord()
    ShowCount(count)
    return true
}

TrimRange(r) {
    ; Absatzzeichen, Tabellenzellen-Ende usw. am Schluss nicht mitnehmen
    while (r.End > r.Start) {
        c := SubStr(r.Text, -1)
        if (c = "`r" || c = Chr(7) || c = "`n")
            r.MoveEnd(1, -1)
        else
            break
    }
    return r
}

; ---------- Alle anderen Programme: Zwischenablage ----------
CorrectViaClipboard(engine) {
    saved := ClipboardAll()
    A_Clipboard := ""
    Send("^c")
    if !ClipWait(1) {
        A_Clipboard := saved
        Tip(Tr("noSel"))
        SetTimer(() => Tip(), -1500)
        return
    }
    text := A_Clipboard
    html := GetClipboardHtmlFragment()
    hwnd := WinExist("A")                ; Fenster merken, um vor dem Einfuegen zu pruefen

    Tip(Tr("correcting", EngineName(engine)))
    count := -1
    try {
        if (engine = "lt") {
            result := (html != "") ? LT_CorrectHtml(html, &count) : LT_CorrectText(text, &count)
        } else {
            if (html != "") {
                ; Formatierter Text (Browser, Web-Editoren): HTML korrigieren, Tags unveraendert lassen
                result := CallClaude(html, BuildPrompt() . " The text is an HTML fragment. Correct only the visible text. "
                    . "All HTML tags, attributes, blank lines, <br> and &nbsp; must stay exactly unchanged. Output only the corrected HTML." . COUNT_HINT())
            } else {
                result := CallClaude(text, BuildPrompt() . " Keep all line breaks and blank lines exactly." . COUNT_HINT())
            }
            if (result != "") {
                count := ExtractCount(&result)
                result := RegExReplace(result, "s)^\s*``````(html)?\R(.*)\R``````\s*$", "$2")  ; evtl. Codeblock entfernen
            }
        }
    } catch as e {
        Tip()
        A_Clipboard := saved
        DarkMsg(Tr("engineErr", EngineName(engine), e.Message), "warn")
        return
    }
    Tip()
    if (result = "") {
        A_Clipboard := saved
        return
    }

    ; Keine Aenderung -> gar nicht einfuegen (nichts kann kaputtgehen)
    if (Trim(result, " `t`r`n") == Trim((html != "") ? html : text, " `t`r`n")) {   ; == beachtet Gross-/Kleinschreibung
        A_Clipboard := saved
        ShowCount(0)
        return
    }

    ; Sicherheitspruefung: Ist noch dasselbe Fenster aktiv und derselbe Text markiert?
    ; (Hat der Benutzer waehrend der Korrektur woanders geklickt, wird NICHT eingefuegt.)
    unchanged := SelectionUnchanged(hwnd, text)
    Sleep(300)                           ; Quellprogramm (Browser) Zwischenablage fertig schreiben lassen

    if (html != "") {
        ; Alle Absaetze in Zeilenumbrueche umwandeln -> reiner Inline-Inhalt, der Editor baut keine Bloecke um
        result := RegExReplace(result, "is)</(p|div)>\s*<(p|div)\b[^>]*>", "<br />")
        result := RegExReplace(result, "is)^\s*<(p|div)\b[^>]*>", "")
        result := RegExReplace(result, "is)</(p|div)>\s*$", "")
        plain := RegExReplace(RegExReplace(result, "i)<br\s*/?>|</p>|</div>|</li>", "`r`n"), "<[^>]+>")
        plain := StrReplace(StrReplace(StrReplace(StrReplace(plain, "&nbsp;", " "), "&lt;", "<"), "&gt;", ">"), "&amp;", "&")
    } else {
        if (SubStr(text, -1) = "`n")
            result .= "`r`n"
        plain := result
    }
    ; Zwischenablage setzen und pruefen (bis zu 5 Versuche) - nie eine leere/falsche Zwischenablage einfuegen
    ok := false
    loop 5 {
        if (html != "")
            SetClipboardHtml(result, plain)
        else
            A_Clipboard := plain
        Sleep(150)
        if (ClipNorm(A_Clipboard) == ClipNorm(plain) && ClipNorm(plain) != "") {
            ok := true
            break
        }
        Sleep(200)
    }
    if !ok {
        A_Clipboard := saved
        DarkMsg(Tr("clipFail"), "warn")
        return
    }
    if !unchanged {
        ; Nichts einfuegen - korrigierter Text bleibt in der Zwischenablage
        DarkMsg(Tr("selChanged"), "warn")
        return
    }
    Send("^v")
    Sleep(400)
    A_Clipboard := saved
    ShowCount(count)
}

; Prueft, ob dasselbe Fenster aktiv und noch exakt derselbe Text markiert ist
SelectionUnchanged(hwnd, text) {
    if (WinExist("A") != hwnd)
        return false
    A_Clipboard := ""
    Send("^c")
    if !ClipWait(1)
        return false                     ; nichts mehr markiert
    return ClipNorm(A_Clipboard) == ClipNorm(text)
}

; Text fuer Vergleiche normalisieren (Zeilenenden, geschuetzte Leerzeichen, Raender)
ClipNorm(s) {
    s := StrReplace(RegExReplace(s, "\R", "`n"), Chr(0xA0), " ")
    return Trim(s, " `t`r`n")
}

; ---------- Fehlerzaehler ----------
ExtractCount(&out) {
    count := -1
    if RegExMatch(out, "<<<FEHLER:\s*(\d+)\s*>>>", &m) {
        count := Integer(m[1])
        out := RTrim(StrReplace(out, m[0]), "`r`n `t")
    }
    ; Nur den Text zwischen <<<TEXT>>> und <<<ENDE>>> verwenden, damit Erklaerungen von Claude nie eingefuegt werden
    p := InStr(out, "<<<ENDE>>>", true)
    if p
        out := RTrim(SubStr(out, 1, p - 1), "`r`n `t")
    p := InStr(out, "<<<TEXT>>>", true)
    if p
        out := RegExReplace(SubStr(out, p + 10), "^[ \t]*\R?", "")
    return count
}

ShowCount(count) {
    msg := (count < 0) ? Tr("cntDone") : (count = 0) ? Tr("cntNone") : (count = 1) ? Tr("cntOne") : Tr("cntMany", count)
    Notify(msg)
    Tip(msg)
    SetTimer(() => Tip(), -3000)
}

; ---------- HTML-Zwischenablage ----------
GetClipboardHtmlFragment() {
    fmt := DllCall("RegisterClipboardFormat", "Str", "HTML Format", "UInt")
    if !DllCall("IsClipboardFormatAvailable", "UInt", fmt)
        return ""
    if !DllCall("OpenClipboard", "Ptr", A_ScriptHwnd)
        return ""
    s := ""
    if (h := DllCall("GetClipboardData", "UInt", fmt, "Ptr")) {
        p := DllCall("GlobalLock", "Ptr", h, "Ptr")
        s := StrGet(p, DllCall("GlobalSize", "Ptr", h, "UPtr"), "UTF-8")
        DllCall("GlobalUnlock", "Ptr", h)
    }
    DllCall("CloseClipboard")
    if RegExMatch(s, "s)<!--StartFragment-->(.*)<!--EndFragment-->", &m)
        return m[1]
    return ""
}

SetClipboardHtml(fragment, plain) {
    pre := "<html><body><!--StartFragment-->", post := "<!--EndFragment--></body></html>"
    hdrTpl := "Version:0.9`r`nStartHTML:{1:010}`r`nEndHTML:{2:010}`r`nStartFragment:{3:010}`r`nEndFragment:{4:010}`r`n"
    hdrLen := StrLen(Format(hdrTpl, 0, 0, 0, 0))
    b := (s) => StrPut(s, "UTF-8") - 1
    startHtml := hdrLen
    startFrag := startHtml + b(pre)
    endFrag := startFrag + b(fragment)
    endHtml := endFrag + b(post)
    data := Format(hdrTpl, startHtml, endHtml, startFrag, endFrag) pre fragment post

    fmt := DllCall("RegisterClipboardFormat", "Str", "HTML Format", "UInt")
    ; Zwischenablage kann kurz von einem anderen Programm belegt sein -> mehrmals versuchen
    loop 10 {
        if DllCall("OpenClipboard", "Ptr", A_ScriptHwnd)
            break
        if (A_Index = 10)
            return false
        Sleep(50)
    }
    DllCall("EmptyClipboard")
    ; HTML (UTF-8)
    size := b(data) + 1
    h := DllCall("GlobalAlloc", "UInt", 0x42, "UPtr", size, "Ptr")
    StrPut(data, DllCall("GlobalLock", "Ptr", h, "Ptr"), "UTF-8")
    DllCall("GlobalUnlock", "Ptr", h)
    DllCall("SetClipboardData", "UInt", fmt, "Ptr", h)
    ; Unicode-Text
    size := (StrLen(plain) + 1) * 2
    h2 := DllCall("GlobalAlloc", "UInt", 0x42, "UPtr", size, "Ptr")
    StrPut(plain, DllCall("GlobalLock", "Ptr", h2, "Ptr"), "UTF-16")
    DllCall("GlobalUnlock", "Ptr", h2)
    DllCall("SetClipboardData", "UInt", 13, "Ptr", h2)
    DllCall("CloseClipboard")
    return true
}

; ====================================================================
; Claude
; ====================================================================
CallClaude(text, prompt) {
    claudeExe := FindClaude()
    if (claudeExe = "") {
        DarkMsg(Tr("claudeMissing"), "warn")
        return ""
    }
    tmp := A_Temp "\rs_claude"
    DirCreate(tmp)
    inFile := tmp "\in.txt", outFile := tmp "\out.txt"
    try FileDelete(inFile)
    try FileDelete(outFile)
    FileAppend(text, inFile, "UTF-8-RAW")

    cmd := A_ComSpec ' /c ""' claudeExe '" -p "' prompt '" --model sonnet --effort low --tools "" --strict-mcp-config --setting-sources "" --no-session-persistence < "' inFile '" > "' outFile '""'
    exitCode := RunWait(cmd, tmp, "Hide")

    result := ""
    try result := FileRead(outFile, "UTF-8")
    result := RTrim(result, "`r`n")
    if (exitCode != 0 || Trim(result) = "") {
        DarkMsg(Tr("claudeFail", exitCode, result), "error")
        return ""
    }
    return result
}

FindClaude() {
    for p in [EnvGet("USERPROFILE") "\.local\bin\claude.exe", EnvGet("APPDATA") "\npm\claude.cmd"]
        if FileExist(p)
            return p
    newest := "", newestTime := ""
    Loop Files EnvGet("LOCALAPPDATA") "\Claude-Data\claude.exe", "R" {
        if (A_LoopFileTimeModified > newestTime)
            newest := A_LoopFileFullPath, newestTime := A_LoopFileTimeModified
    }
    return newest
}

; ====================================================================
; LanguageTool
; ====================================================================
; Fragt LanguageTool ab und liefert gefilterte Korrekturen [{off, len, rep}] (off 0-basiert).
; Filter (Wunsch des Benutzers bzw. Schutz vor Fehlkorrekturen):
;  - nur der erste Vorschlag; Eszett -> ss (nur bei de-CH)
;  - keine Aenderungen an Strichen/Pfeilen (- – — →), keine Typografie-/Stil-Regeln
;  - keine "Tippfehler"-Korrektur bei Abkuerzungen/Codes (Ziffern oder mehrere Grossbuchstaben, z. B. LAT8, AHO)
LT_Check(text) {
    EnsureLTServer(true)
    req := ComObject("WinHttp.WinHttpRequest.5.1")
    req.SetTimeouts(5000, 5000, 10000, 20000)
    req.Open("POST", LT_URL, false)
    req.SetRequestHeader("Content-Type", "application/x-www-form-urlencoded")
    req.SetRequestHeader("Accept", "application/json")
    req.Send("language=" CORR_INFO[CORR_LANG][3] "&text=" UriEncode(text))
    if (req.Status != 200)
        throw Error(Tr("ltStatus", req.Status, SubStr(req.ResponseText, 1, 200)))
    data := JsonParse(req.ResponseText)
    out := []
    for m in data["matches"] {
        reps := m["replacements"]
        if (reps.Length = 0)
            continue
        off := m["offset"], len := m["length"]
        orig := SubStr(text, off + 1, len)
        rep := reps[1]["value"]
        if (CORR_LANG = "de-CH")
            rep := StrReplace(rep, "ß", "ss")
        rule := m["rule"]
        cat := rule["category"]["id"]
        if (cat = "TYPOGRAPHY" || cat = "STYLE" || cat = "REDUNDANCY" || cat = "COLLOQUIALISMS")
            continue
        if (RegExReplace(orig, "[^-–—→]") !== RegExReplace(rep, "[^-–—→]"))
            continue                     ; Striche/Pfeile nicht veraendern
        if (rule.Has("issueType") && rule["issueType"] = "misspelling"
            && RegExMatch(orig, "\d|[A-ZÄÖÜ].*[A-ZÄÖÜ]"))
            continue                     ; Abkuerzung/Code nicht "korrigieren"
        if (rep == orig)
            continue
        out.Push({off: off, len: len, rep: rep})
    }
    return out
}

; Laeuft der lokale Server? Wenn nicht: starten (unsichtbar). wait=true wartet bis max. 60 s auf Bereitschaft.
LTServerUp() {
    try {
        req := ComObject("WinHttp.WinHttpRequest.5.1")
        req.SetTimeouts(500, 500, 1000, 2000)
        req.Open("GET", "http://127.0.0.1:" LT_PORT "/v2/languages", false)
        req.Send()
        return req.Status = 200
    }
    return false
}

EnsureLTServer(wait) {
    static started := 0
    if LTServerUp()
        return true
    jar := ""
    Loop Files LT_DIR "\languagetool-server.jar", "R"
        jar := A_LoopFileFullPath
    java := FindJava()
    if (jar = "" || java = "") {
        if wait
            throw Error(Tr("ltMissing"))
        return false
    }
    if (A_TickCount - started > 90000) {     ; nicht mehrfach starten
        SplitPath(jar, , &jarDir)
        Run('"' java '" -Xmx768m -cp "' jar '" org.languagetool.server.HTTPServer --port ' LT_PORT, jarDir, "Hide")
        started := A_TickCount
        SetTimer(LTWarmUp, 2000)             ; nach dem Start Woerterbuecher im Hintergrund laden
    }
    if !wait
        return false
    Tip(Tr("ltStarting"))
    loop 60 {
        Sleep(1000)
        if LTServerUp() {
            Tip()
            return true
        }
    }
    Tip()
    throw Error(Tr("ltNoStart", LT_PORT))
}

; Beendet nur Java-Prozesse, deren Befehlszeile languagetool-server.jar enthaelt (keine anderen Java-Programme)
StopLTServer() {
    try {
        for p in ComObjGet("winmgmts:").ExecQuery("SELECT ProcessId, CommandLine FROM Win32_Process WHERE Name LIKE 'java%'")
            if InStr(p.CommandLine, "languagetool-server.jar")
                ProcessClose(p.ProcessId)
    }
}

; Aufwaermen: Die erste Pruefung nach dem Serverstart dauert 15-25 s (Woerterbuecher laden).
; Deshalb sofort nach dem Start eine Pruefung asynchron (blockiert die Tastenkombinationen nicht) schicken.
LTWarmUp() {
    static tries := 0, req := ""
    tries++
    if (tries > 45) {                    ; max. ca. 90 s warten
        SetTimer(LTWarmUp, 0), tries := 0
        return
    }
    if !LTServerUp()
        return
    SetTimer(LTWarmUp, 0), tries := 0
    try {
        req := ComObject("WinHttp.WinHttpRequest.5.1")
        req.SetTimeouts(5000, 5000, 10000, 60000)
        req.Open("POST", LT_URL, true)    ; true = asynchron
        req.SetRequestHeader("Content-Type", "application/x-www-form-urlencoded")
        req.Send("language=" CORR_INFO[CORR_LANG][3] "&text=" UriEncode("Test."))
    }
}

FindJava() {
    ; 1. Von Einrichten.ps1 hinterlegter Pfad (Java 17+, LanguageTool laeuft nicht mit Java 8)
    try {
        p := Trim(FileRead(LT_DIR "\java.txt", "UTF-8"), " `t`r`n")
        if FileExist(p)
            return p
    }
    for base in [EnvGet("JAVA_HOME"), EnvGet("ProgramFiles") "\Microsoft", EnvGet("ProgramFiles") "\Eclipse Adoptium", EnvGet("ProgramFiles") "\Java", EnvGet("LOCALAPPDATA") "\Programs"] {
        if (base = "")
            continue
        found := ""
        Loop Files base "\javaw.exe", "R"
            found := A_LoopFileFullPath
        if (found != "")
            return found
    }
    try {
        p := ComObject("WScript.Shell").Exec(A_ComSpec " /c where javaw.exe").StdOut.ReadLine()
        if FileExist(p)
            return p
    }
    return ""
}

; Korrekturen (absteigend, ohne Ueberlappung) auf einen Text anwenden
LT_Apply(text, matches, &count) {
    count := 0
    sorted := LT_SortDesc(matches)
    lastStart := StrLen(text) + 1
    for m in sorted {
        if (m.off + m.len > lastStart)
            continue                     ; ueberlappt mit bereits angewendeter Korrektur
        text := SubStr(text, 1, m.off) m.rep SubStr(text, m.off + m.len + 1)
        lastStart := m.off
        count++
    }
    return text
}

LT_SortDesc(matches) {
    arr := matches.Clone()
    ; einfacher Insertion-Sort nach off absteigend (wenige Eintraege)
    loop arr.Length - 1 {
        i := A_Index + 1
        cur := arr[i], j := i - 1
        while (j >= 1 && arr[j].off < cur.off) {
            arr[j + 1] := arr[j]
            j--
        }
        arr[j + 1] := cur
    }
    return arr
}

LT_CorrectText(text, &count) {
    return LT_Apply(text, LT_Check(text), &count)
}

; Word-Absaetze: alle in einem Aufruf (durch Leerzeilen getrennt), Korrekturen je Absatz anwenden
LT_CorrectParagraphs(texts, &count) {
    count := 0
    joined := "", starts := []
    for t in texts {
        starts.Push(StrLen(joined))
        joined .= t "`n`n"
    }
    try matches := LT_Check(joined)
    catch as e {
        DarkMsg(Tr("engineErr", "LanguageTool", e.Message), "warn")
        return ""
    }
    results := Map()
    for i, t in texts {
        s := starts[i], e := s + StrLen(t), mine := []
        for m in matches
            if (m.off >= s && m.off + m.len <= e)
                mine.Push({off: m.off - s, len: m.len, rep: m.rep})
        results[i] := LT_Apply(t, mine, &c)
        count += c
    }
    return results
}

; HTML: sichtbaren Text extrahieren, pruefen, Korrekturen nur innerhalb zusammenhaengender Textstellen
; (ohne Tags dazwischen) zurueck ins HTML schreiben. Tags bleiben unveraendert.
LT_CorrectHtml(html, &count) {
    count := 0
    plain := "", map := []
    pos := 1, n := StrLen(html)
    while (pos <= n) {
        ch := SubStr(html, pos, 1)
        if (ch = "<") {
            e := InStr(html, ">", , pos)
            if !e
                e := n
            tag := SubStr(html, pos, e - pos + 1)
            if RegExMatch(tag, "i)^<(br\b|/p>|/div>|/li>|/h\d>|/tr>)") {
                plain .= "`n", map.Push(0)
            }
            pos := e + 1
        } else if (ch = "&" && RegExMatch(html, "i)&(#\d+|#x[0-9a-f]+|[a-z]+\d*);", &em, pos) && em.Pos = pos) {
            plain .= HtmlEntity(em[1]), map.Push({s: pos, l: em.Len})
            pos += em.Len
        } else {
            plain .= ch, map.Push({s: pos, l: 1})
            pos++
        }
    }
    matches := LT_SortDesc(LT_Check(plain))
    lastStart := n + 1
    for m in matches {
        if (m.len < 1)
            continue
        ; alle Zeichen der Fundstelle muessen echter, zusammenhaengender Text sein
        okRange := true, prevEnd := 0
        loop m.len {
            e := map[m.off + A_Index]
            if !IsObject(e) || (prevEnd && e.s != prevEnd) {
                okRange := false
                break
            }
            prevEnd := e.s + e.l
        }
        if !okRange
            continue
        hs := map[m.off + 1].s, he := prevEnd    ; he = erste Position nach der Fundstelle
        if (he > lastStart)
            continue
        html := SubStr(html, 1, hs - 1) HtmlEscape(m.rep) SubStr(html, he)
        lastStart := hs
        count++
    }
    return html
}

HtmlEntity(name) {
    static named := Map("nbsp", " ", "amp", "&", "lt", "<", "gt", ">", "quot", '"', "apos", "'")
    if (SubStr(name, 1, 2) = "#x")
        return Chr(Integer("0x" SubStr(name, 3)))
    if (SubStr(name, 1, 1) = "#")
        return Chr(Integer(SubStr(name, 2)))
    return named.Has(StrLower(name)) ? named[StrLower(name)] : "?"
}

HtmlEscape(s) => StrReplace(StrReplace(StrReplace(s, "&", "&amp;"), "<", "&lt;"), ">", "&gt;")

UriEncode(s) {
    buf := Buffer(StrPut(s, "UTF-8"))
    StrPut(s, buf, "UTF-8")
    out := ""
    loop buf.Size - 1 {
        b := NumGet(buf, A_Index - 1, "UChar")
        if (b >= 0x30 && b <= 0x39) || (b >= 0x41 && b <= 0x5A) || (b >= 0x61 && b <= 0x7A) || b = 0x2D || b = 0x2E || b = 0x5F || b = 0x7E
            out .= Chr(b)
        else
            out .= Format("%{:02X}", b)
    }
    return out
}

; ---------- Minimaler JSON-Parser (Objekte -> Map, Arrays -> Array) ----------
JsonParse(s) {
    pos := 1
    v := JsonValue(s, &pos)
    return v
}

JsonSkip(s, &pos) {
    while (pos <= StrLen(s) && InStr(" `t`r`n", SubStr(s, pos, 1)))
        pos++
}

JsonValue(s, &pos) {
    JsonSkip(s, &pos)
    ch := SubStr(s, pos, 1)
    if (ch = "{") {
        obj := Map(), pos++
        JsonSkip(s, &pos)
        if (SubStr(s, pos, 1) = "}") {
            pos++
            return obj
        }
        loop {
            JsonSkip(s, &pos)
            key := JsonString(s, &pos)
            JsonSkip(s, &pos)
            pos++                        ; ':'
            obj[key] := JsonValue(s, &pos)
            JsonSkip(s, &pos)
            c := SubStr(s, pos, 1), pos++
            if (c = "}")
                return obj
        }
    }
    if (ch = "[") {
        arr := [], pos++
        JsonSkip(s, &pos)
        if (SubStr(s, pos, 1) = "]") {
            pos++
            return arr
        }
        loop {
            arr.Push(JsonValue(s, &pos))
            JsonSkip(s, &pos)
            c := SubStr(s, pos, 1), pos++
            if (c = "]")
                return arr
        }
    }
    if (ch = '"')
        return JsonString(s, &pos)
    if RegExMatch(s, "-?\d+(\.\d+)?([eE][-+]?\d+)?", &m, pos) && m.Pos = pos {
        pos += m.Len
        return m[1] = "" && m[2] = "" ? Integer(m[0]) : Float(m[0])
    }
    if (SubStr(s, pos, 4) = "true") {
        pos += 4
        return true
    }
    if (SubStr(s, pos, 5) = "false") {
        pos += 5
        return false
    }
    if (SubStr(s, pos, 4) = "null") {
        pos += 4
        return ""
    }
    throw Error("JSON-Fehler bei Position " pos)
}

JsonString(s, &pos) {
    pos++                                ; oeffnendes "
    out := ""
    loop {
        ch := SubStr(s, pos, 1)
        if (ch = "")
            throw Error("JSON: String nicht abgeschlossen")
        if (ch = '"') {
            pos++
            return out
        }
        if (ch = "\") {
            nx := SubStr(s, pos + 1, 1)
            switch nx, true {
                case "n": out .= "`n"
                case "t": out .= "`t"
                case "r": out .= "`r"
                case "b": out .= Chr(8)
                case "f": out .= Chr(12)
                case "u":
                    out .= Chr(Integer("0x" SubStr(s, pos + 2, 4)))
                    pos += 4
                default: out .= nx
            }
            pos += 2
            continue
        }
        out .= ch, pos++
    }
}
