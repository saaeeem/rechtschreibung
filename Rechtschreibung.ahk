#Requires AutoHotkey v2.0
#SingleInstance Force
; Rechtschreibkorrektur (Deutsch Schweiz) fuer markierten Text mit zwei Tastenkombinationen:
;  - Claude (Claude Code CLI, Abo, beste Qualitaet)
;  - LanguageTool (gratis, lokaler Server auf diesem PC)
; Quelle und Updates: https://github.com/saaeeem/rechtschreibung (Releases). Ohne Gewaehr, siehe LICENSE.
; Tastenkombinationen: Einstellungsfenster (Tray-Menue, Startmenue-Verknuepfung, Parameter /einstellungen).
; In Word/Outlook wird Absatz fuer Absatz direkt im Dokument ersetzt,
; damit Aufzaehlungen, Absatzformate und Layout erhalten bleiben.
; Ueberall sonst: kopieren -> korrigieren -> pruefen -> einfuegen.

global PROMPT := "Korrigiere Rechtschreibung, Grammatik und Zeichensetzung nach Schweizer Rechtschreibung (de-CH, ss statt Eszett). "
    . "Behalte Inhalt, Stil und Wortwahl bei. "
    . "Fuege keine Bindestriche, Gedankenstriche oder langen Striche hinzu, die im Original nicht vorhanden sind (z. B. 4G Router bleibt 4G Router), und ersetze vorhandene Striche nicht durch andere Strichzeichen. "
    . "Gib ausschliesslich den korrigierten Text aus, ohne Kommentar, ohne Erklaerung der Korrekturen, ohne Anfuehrungszeichen."
global COUNT_HINT := " Aufbau der Antwort: erste Zeile <<<TEXT>>>, dann nur der korrigierte Text, dann eine eigene Zeile <<<ENDE>>>, "
    . "dann eine eigene Zeile <<<FEHLER:n>>>, wobei n die Anzahl der korrigierten Fehler ist. Sonst nichts, keine Erklaerungen."

; ---------- Einstellungen (pro Geraet, lokal) ----------
global SETTINGS_FILE := EnvGet("LOCALAPPDATA") "\Programs\Rechtschreibung\settings.ini"
global DEFAULT_HK_CLAUDE := "^!q"
global DEFAULT_HK_LT := "^!w"
; LanguageTool laeuft IMMER lokal (Wunsch des Benutzers: kein Text an externe Server).
; Installation: %LOCALAPPDATA%\Programs\LanguageTool (durch Einrichten.ps1), Java noetig.
; Der Server wird beim Start im Hintergrund gestartet (EnsureLTServer).
global LT_PORT := 8081
; 127.0.0.1 statt "localhost": WinHttp versucht bei "localhost" zuerst IPv6 und haengt dann bis zum Timeout
global LT_URL := "http://127.0.0.1:" LT_PORT "/v2/check"
global LT_DIR := EnvGet("LOCALAPPDATA") "\Programs\LanguageTool"
global HK_CLAUDE := "", HK_LT := ""
global LT_ACTIVE := false               ; Haken "LanguageTool verwenden" (settings.ini [LanguageTool] Aktiv)
global BUSY := false
global REGISTERED := []                 ; aktuell registrierte Tastenkombinationen

; ---------- Update (GitHub-Releases) ----------
; Lokal (%LOCALAPPDATA%\Programs\Rechtschreibung) liegt immer nur 1 Version.
; Nur beim Start (verzoegert, damit das Netzwerk bereit ist):
;  1. Rechtschreibung.ahk vom neusten Release auf GitHub laden. Offline / Fehler -> still nichts tun.
;  2. Weicht sie von der lokalen Version ab: pruefen (/validate), lokal installieren, neu starten.
global RELEASE_URL := "https://github.com/saaeeem/rechtschreibung/releases/latest/download/"
global UPDATE_DELAY := 20000            ; ms nach dem Start

; ---------- Start (MUSS nach allen globalen Variablen stehen) ----------
SetTimer(CheckForUpdate, -UPDATE_DELAY)
LoadSettings()
RegisterHotkeys()
SetupTray()
if (LT_ACTIVE && HK_LT != "")
    SetTimer(() => EnsureLTServer(false), -2000)   ; LanguageTool-Server im Hintergrund vorwaermen
; Einstellungsfenster beim ersten Start (neue Installation / Update auf diese Version) oder mit /einstellungen
if (!FileExist(SETTINGS_FILE) || HasArg("/einstellungen"))
    ShowSettings()

HasArg(name) {
    for a in A_Args
        if (a = name)
            return true
    return false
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
            TrayTip("Neue Version enthaelt Fehler - nicht installiert", "Rechtschreibung")
            return
        }
        ; Installationsskript fuer LanguageTool gleich mit aktualisieren (Fehler hier sind egal)
        if DownloadFile(RELEASE_URL "LanguageTool-Installieren.ps1", A_Temp "\rs_lt.ps1")
            try FileCopy(A_Temp "\rs_lt.ps1", A_ScriptDir "\LanguageTool-Installieren.ps1", 1)
        FileCopy(tmp, A_ScriptFullPath, 1)
    } catch
        return
    TrayTip("Neue Version installiert", "Rechtschreibung")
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
    global HK_CLAUDE, HK_LT, LT_ACTIVE
    HK_CLAUDE := IniRead(SETTINGS_FILE, "Tasten", "Claude", DEFAULT_HK_CLAUDE)
    HK_LT := IniRead(SETTINGS_FILE, "Tasten", "LanguageTool", DEFAULT_HK_LT)
    LT_ACTIVE := IniRead(SETTINGS_FILE, "LanguageTool", "Aktiv", "0") = "1"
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

RegisterHotkeys() {
    global REGISTERED
    for k in REGISTERED
        try Hotkey(k, "Off")
    REGISTERED := []
    errors := ""
    if (HK_CLAUDE != "") {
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
        MsgBox("Diese Tastenkombination(en) konnten nicht aktiviert werden:`n" errors, "Rechtschreibung", 0x40030)
    A_IconTip := "Rechtschreibung`nClaude: " HotkeyText(HK_CLAUDE) "`nLanguageTool: " (LT_ACTIVE ? HotkeyText(HK_LT) : "(nicht verwendet)")
}

; "^!q" -> "Ctrl+Alt+Q"
HotkeyText(hk) {
    if (hk = "")
        return "(aus)"
    t := ""
    loop parse hk {
        c := A_LoopField
        if (c = "^")
            t .= "Ctrl+"
        else if (c = "!")
            t .= "Alt+"
        else if (c = "+")
            t .= "Shift+"
        else if (c = "#")
            t .= "Win+"
        else {
            t .= StrUpper(SubStr(hk, A_Index))
            break
        }
    }
    return t
}

SetupTray() {
    A_TrayMenu.Delete()
    A_TrayMenu.Add("Tastenkombinationen ändern …", (*) => ShowSettings())
    A_TrayMenu.Add()
    A_TrayMenu.Add("Beenden", (*) => ExitApp())
    A_TrayMenu.Default := "Tastenkombinationen ändern …"
}

ShowSettings() {
    static g := ""
    if IsObject(g) {
        try {
            g.Show()
            return
        }
    }
    g := Gui("+AlwaysOnTop", "Rechtschreibung – Tastenkombinationen")
    g.SetFont("s10", "Segoe UI")
    g.Add("Text", "w420", "Markierten Text korrigieren (Deutsch Schweiz).`nIn das Feld klicken und die gewünschte Tastenkombination drücken.")
    g.Add("Text", "y+14 w420", "Korrektur mit Claude (beste Qualität, Claude-Abo):")
    hc := g.Add("Hotkey", "w200", HK_CLAUDE)
    cbLt := g.Add("Checkbox", "y+14 w420" (LT_ACTIVE ? " Checked" : ""), "LanguageTool zusätzlich verwenden (gratis, lokal auf diesem PC)")
    hlLabel := g.Add("Text", "xp+20 y+6 w400", "Korrektur mit LanguageTool (einfachere Korrektur):")
    hl := g.Add("Hotkey", "w200", HK_LT)
    g.SetFont("s8 cGray")
    ltInfo := g.Add("Text", "w400", "Benötigt Java 17 und LanguageTool (ca. 240 MB Download), belegt im Betrieb ca. 0,3–0,7 GB RAM.")
    g.Add("Text", "xm w420", "Claude: Text wird an Anthropic gesendet. LanguageTool: Text bleibt auf diesem PC.`n"
        . "Feld leer lassen = Tastenkombination deaktiviert.`n"
        . "Ändern jederzeit über das Tray-Symbol (H) oder die Startmenü-Verknüpfung «Rechtschreibung – Tastenkombinationen».")
    g.SetFont("s10 cDefault")
    btnOk := g.Add("Button", "y+14 w100 Default", "Speichern")
    btnReset := g.Add("Button", "x+10 w140", "Standardwerte")
    btnCancel := g.Add("Button", "x+10 w100", "Abbrechen")

    UpdateLtControls(*) {
        hl.Enabled := cbLt.Value, hlLabel.Enabled := cbLt.Value
    }
    UpdateLtControls()
    cbLt.OnEvent("Click", UpdateLtControls)
    btnReset.OnEvent("Click", (*) => (hc.Value := DEFAULT_HK_CLAUDE, hl.Value := DEFAULT_HK_LT))
    btnCancel.OnEvent("Click", (*) => g.Hide())
    g.OnEvent("Close", (*) => g.Hide())
    g.OnEvent("Escape", (*) => g.Hide())
    btnOk.OnEvent("Click", SaveSettings)
    g.Show()

    SaveSettings(*) {
        global HK_CLAUDE, HK_LT, LT_ACTIVE
        useLt := cbLt.Value = 1
        c := hc.Value, l := hl.Value
        if (c = "" && (!useLt || l = "")) {
            MsgBox("Bitte mindestens eine Tastenkombination festlegen.", "Rechtschreibung", "48 Owner" g.Hwnd)
            return
        }
        if (useLt && c != "" && c = l) {
            MsgBox("Die beiden Tastenkombinationen müssen verschieden sein.", "Rechtschreibung", "48 Owner" g.Hwnd)
            return
        }
        for k in (useLt ? [c, l] : [c])
            if (k != "" && !RegExMatch(k, "[\^!#]")) {
                MsgBox("Bitte eine Kombination mit Ctrl oder Alt verwenden (z. B. Ctrl+Alt+Q),`n"
                    . "sonst wird die Taste beim normalen Schreiben ausgelöst: " HotkeyText(k), "Rechtschreibung", "48 Owner" g.Hwnd)
                return
            }
        ; LanguageTool gewaehlt, aber nicht installiert -> nach Rueckfrage installieren
        if (useLt && !LTInstalled()) {
            inst := LTInstallerPath()
            if (inst = "") {
                MsgBox("LanguageTool ist nicht installiert und das Installationsskript (LanguageTool-Installieren.ps1) wurde nicht gefunden.`n"
                    . "Besteht eine Internetverbindung? LanguageTool bleibt deaktiviert.", "Rechtschreibung", "48 Owner" g.Hwnd)
                useLt := false
            } else if (MsgBox("LanguageTool ist auf diesem PC noch nicht installiert.`n`n"
                . "Jetzt installieren?`n- Java 17 (Microsoft OpenJDK, Administrator-Abfrage)`n- LanguageTool von languagetool.org (ca. 240 MB)`n`n"
                . "Die Installation läuft in einem eigenen Fenster.", "Rechtschreibung", "0x24 Owner" g.Hwnd) = "Yes") {
                Run('powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' inst '"')
            } else {
                useLt := false
            }
        }
        DirCreate(EnvGet("LOCALAPPDATA") "\Programs\Rechtschreibung")
        IniWrite(c, SETTINGS_FILE, "Tasten", "Claude")
        IniWrite(l, SETTINGS_FILE, "Tasten", "LanguageTool")
        IniWrite(useLt ? "1" : "0", SETTINGS_FILE, "LanguageTool", "Aktiv")
        HK_CLAUDE := c, HK_LT := l, LT_ACTIVE := useLt
        cbLt.Value := useLt
        RegisterHotkeys()
        if (useLt && l != "")
            SetTimer(() => EnsureLTServer(false), -500)
        else
            StopLTServer()                    ; LanguageTool abgewaehlt -> RAM sofort freigeben
        g.Hide()
        TrayTip("Claude: " HotkeyText(c) "`nLanguageTool: " (useLt ? HotkeyText(l) : "nicht verwendet"), "Tastenkombinationen gespeichert")
    }
}

; ====================================================================
; Korrektur
; ====================================================================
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
                MsgBox("Word-Korrektur fehlgeschlagen: " e.Message "`nEs wird der normale Modus verwendet.", "Rechtschreibung", 0x40030)
            }
        }
        if !done
            CorrectViaClipboard(engine)
    } catch as e {
        ToolTip()
        MsgBox("Fehler bei der Korrektur: " e.Message "`nEs wurde nichts geändert.", "Rechtschreibung", 0x40010)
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

    ToolTip(EngineName(engine) ": korrigiere " texts.Length " Absatz/Absaetze ...")
    if (engine = "lt") {
        results := LT_CorrectParagraphs(texts, &count)
        ToolTip()
        if !IsObject(results)
            return true
    } else {
        ; Alle Absaetze in einem Aufruf, mit Markern getrennt
        input := ""
        for i, t in texts
            input .= "<<<" i ">>>`n" t "`n"
        wPrompt := PROMPT . " Der Text besteht aus Abschnitten, die mit <<<n>>> beginnen. Korrigiere jeden Abschnitt einzeln, "
            . "behalte alle Marker <<<n>>> unveraendert in derselben Reihenfolge bei und fuege keine Abschnitte zusammen." . COUNT_HINT
        out := CallClaude(input, wPrompt)
        ToolTip()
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
            MsgBox("Antwort von Claude passte nicht zur Absatzanzahl - nichts geaendert.", "Rechtschreibung", 0x40030)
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
        ToolTip("Kein Text markiert")
        SetTimer(() => ToolTip(), -1500)
        return
    }
    text := A_Clipboard
    html := GetClipboardHtmlFragment()
    hwnd := WinExist("A")                ; Fenster merken, um vor dem Einfuegen zu pruefen

    ToolTip(EngineName(engine) ": korrigiere ...")
    count := -1
    try {
        if (engine = "lt") {
            result := (html != "") ? LT_CorrectHtml(html, &count) : LT_CorrectText(text, &count)
        } else {
            if (html != "") {
                ; Formatierter Text (Browser, Web-Editoren): HTML korrigieren, Tags unveraendert lassen
                result := CallClaude(html, PROMPT . " Der Text ist ein HTML-Fragment. Korrigiere nur den sichtbaren Text. "
                    . "Alle HTML-Tags, Attribute, Leerzeilen, <br> und &nbsp; muessen exakt unveraendert bleiben. Gib nur das korrigierte HTML aus." . COUNT_HINT)
            } else {
                result := CallClaude(text, PROMPT . " Behalte alle Zeilenumbrueche und Leerzeilen exakt bei." . COUNT_HINT)
            }
            if (result != "") {
                count := ExtractCount(&result)
                result := RegExReplace(result, "s)^\s*``````(html)?\R(.*)\R``````\s*$", "$2")  ; evtl. Codeblock entfernen
            }
        }
    } catch as e {
        ToolTip()
        A_Clipboard := saved
        MsgBox(EngineName(engine) " nicht erreichbar oder Fehler:`n" e.Message "`n`nEs wurde nichts geändert.", "Rechtschreibung", 0x40030)
        return
    }
    ToolTip()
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
        MsgBox("Die Zwischenablage konnte nicht zuverlaessig gesetzt werden.`nEs wurde nichts eingefuegt oder geaendert. Bitte nochmals versuchen.", "Rechtschreibung", 0x40030)
        return
    }
    if !unchanged {
        ; Nichts einfuegen - korrigierter Text bleibt in der Zwischenablage
        MsgBox("Die Markierung hat sich waehrend der Korrektur geaendert (anderes Fenster oder andere Stelle angeklickt).`n`n"
            . "Es wurde nichts eingefuegt oder geaendert.`n"
            . "Der korrigierte Text liegt in der Zwischenablage: Text wieder markieren und Ctrl+V druecken.", "Rechtschreibung", 0x40030)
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
    msg := (count < 0) ? "Korrektur fertig" : (count = 0) ? "Keine Fehler gefunden" : (count = 1) ? "1 Fehler korrigiert" : count " Fehler korrigiert"
    TrayTip(msg, "Rechtschreibung")
    ToolTip(msg)
    SetTimer(() => ToolTip(), -3000)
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
        MsgBox("claude.exe nicht gefunden. Bitte Claude Code CLI installieren.", "Rechtschreibung", 0x40030)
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
        MsgBox("Korrektur fehlgeschlagen (Exit " exitCode ").`n" result, "Rechtschreibung", 0x40010)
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
;  - nur der erste Vorschlag; Eszett -> ss (de-CH)
;  - keine Aenderungen an Strichen/Pfeilen (- – — →), keine Typografie-/Stil-Regeln
;  - keine "Tippfehler"-Korrektur bei Abkuerzungen/Codes (Ziffern oder mehrere Grossbuchstaben, z. B. LAT8, AHO)
LT_Check(text) {
    EnsureLTServer(true)
    req := ComObject("WinHttp.WinHttpRequest.5.1")
    req.SetTimeouts(5000, 5000, 10000, 20000)
    req.Open("POST", LT_URL, false)
    req.SetRequestHeader("Content-Type", "application/x-www-form-urlencoded")
    req.SetRequestHeader("Accept", "application/json")
    req.Send("language=de-CH&text=" UriEncode(text))
    if (req.Status != 200)
        throw Error("LanguageTool antwortet mit Status " req.Status ": " SubStr(req.ResponseText, 1, 200))
    data := JsonParse(req.ResponseText)
    out := []
    for m in data["matches"] {
        reps := m["replacements"]
        if (reps.Length = 0)
            continue
        off := m["offset"], len := m["length"]
        orig := SubStr(text, off + 1, len)
        rep := StrReplace(reps[1]["value"], "ß", "ss")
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
            throw Error("LanguageTool ist auf diesem PC nicht installiert (Java oder LanguageTool fehlt).`nIm Einstellungsfenster den Haken «LanguageTool zusätzlich verwenden» setzen, dann wird es installiert.")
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
    ToolTip("LanguageTool wird gestartet ...")
    loop 60 {
        Sleep(1000)
        if LTServerUp() {
            ToolTip()
            return true
        }
    }
    ToolTip()
    throw Error("Der lokale LanguageTool-Server startet nicht (Port " LT_PORT ").")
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
        req.Send("language=de-CH&text=" UriEncode("Das ist ein kurzer Test zum Aufwaermen."))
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
        MsgBox("LanguageTool nicht erreichbar oder Fehler:`n" e.Message "`n`nEs wurde nichts geändert.", "Rechtschreibung", 0x40030)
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
