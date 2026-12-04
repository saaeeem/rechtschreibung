#Requires AutoHotkey v2.0
#SingleInstance Force
; Bruecke von Rechtschreibung v1 (AutoHotkey) zu v2 (Rechtschreibung.exe).
;
; Installierte v1-Geraete laden beim Start die neuste Rechtschreibung.ahk aus den GitHub-Releases,
; pruefen sie und starten sie. Ab v2.0 ist das dieses Skript. Es
;  1. liest update.json im neusten Release und laedt die dort genannte Windows-Datei in denselben Ordner,
;  2. stellt Autostart und Startmenue auf die .exe um,
;  3. startet v2 (v2 uebernimmt die Einstellungen aus settings.ini beim ersten Start selbst),
;  4. loescht sich danach selbst. Damit ist v1 entfernt.
; Ohne Internet: neuer Versuch alle 5 Minuten, v1-Einstellungen bleiben unveraendert.
; Quelle: https://github.com/saaeeem/rechtschreibung (MIT, ohne Gewaehr).

; APP_VERSION wird von v1 fuer die Meldung "Neue Version installiert" gelesen
global APP_VERSION := "v2.0"
global INSTALL_DIR := EnvGet("LOCALAPPDATA") "\Programs\Rechtschreibung"
global EXE := INSTALL_DIR "\Rechtschreibung.exe"
global RELEASES := "https://github.com/saaeeem/rechtschreibung/releases/"
global PROGRAMS := A_AppData "\Microsoft\Windows\Start Menu\Programs"
global RETRY_MS := 5 * 60 * 1000
global ANNOUNCED := false

Persistent()                                 ; fuer die Wiederholung ohne Internet am Leben bleiben
A_IconTip := "Rechtschreibung: Umstellung auf v2 …"

if (A_ScriptDir != INSTALL_DIR) {
    MsgBox("Dieses Skript stellt eine installierte Rechtschreibung v1 auf v2 um und läuft nur in`n"
        . INSTALL_DIR "`n`nNeuinstallation: siehe README auf GitHub.", "Rechtschreibung", "Iconi")
    ExitApp()
}
Migrate()

Migrate() {
    global ANNOUNCED
    if !ANNOUNCED {
        ANNOUNCED := true
        try TrayTip("Rechtschreibung wird auf Version 2 umgestellt …", "Rechtschreibung")
    }
    tmp := INSTALL_DIR "\Rechtschreibung.download.exe"
    url := ExeUrl()
    if !(url != "" && DownloadFile(url, tmp) && IsValidExe(tmp)) {
        try FileDelete(tmp)
        SetTimer(Migrate, -RETRY_MS)          ; offline / GitHub nicht erreichbar -> spaeter nochmals
        return
    }
    try {
        FileMove(tmp, EXE, 1)
    } catch {
        ; .exe laeuft bereits (z. B. von Hand gestartet) -> vorhandene .exe verwenden
        try FileDelete(tmp)
        if !FileExist(EXE) {
            SetTimer(Migrate, -RETRY_MS)
            return
        }
    }

    ; Autostart: Verknuepfung auf Rechtschreibung.ahk durch eine auf die .exe ersetzen
    Shortcut(PROGRAMS "\Startup\Rechtschreibung.lnk", EXE, "")
    ; Startmenue: Eintrag von v1 ersetzen
    try FileDelete(PROGRAMS "\Rechtschreibung - Tastenkombinationen.lnk")
    Shortcut(PROGRAMS "\Rechtschreibung - Einstellungen.lnk", EXE, "--settings")

    Run('"' EXE '"', INSTALL_DIR)
    ; v1 entfernen: dieses Skript (Einstellungen in settings.ini bleiben fuer v2 erhalten)
    try FileDelete(INSTALL_DIR "\Rechtschreibung.bak.ahk")
    try FileDelete(A_ScriptFullPath)
    ExitApp()
}

; Download-Adresse der Windows-Datei aus update.json (Manifest des neusten Releases)
ExeUrl() {
    tmp := A_Temp "\rs_update.json"
    if !DownloadFile(RELEASES "latest/download/update.json", tmp)
        return ""
    try json := FileRead(tmp, "UTF-8")
    catch
        return ""
    if !RegExMatch(json, '"version"\s*:\s*"(v[\d.]+)"', &v)
        return ""
    if !RegExMatch(json, 's)"windows"\s*:\s*\{[^}]*"file"\s*:\s*"([\w.\-]+\.exe)"', &f)
        return ""
    return RELEASES "download/" v[1] "/" f[1]
}

Shortcut(lnk, target, args) {
    try {
        s := ComObject("WScript.Shell").CreateShortcut(lnk)
        s.TargetPath := target
        s.Arguments := args
        s.WorkingDirectory := INSTALL_DIR
        s.Save()
    }
}

; Echte Windows-Programmdatei? (Beginnt mit "MZ" und ist gross genug - keine Fehlerseite)
IsValidExe(path) {
    try {
        if (FileGetSize(path) < 5000000)
            return false
        f := FileOpen(path, "r")
        sig := f.Read(2)
        f.Close()
        return sig == "MZ"
    }
    return false
}

; Laedt eine Datei per HTTPS (folgt Weiterleitungen). true bei Erfolg.
DownloadFile(url, path) {
    try {
        req := ComObject("WinHttp.WinHttpRequest.5.1")
        req.SetTimeouts(5000, 5000, 10000, 120000)
        req.Open("GET", url, false)
        req.Send()
        if (req.Status != 200)
            return false
        st := ComObject("ADODB.Stream")
        st.Type := 1                         ; binaer
        st.Open()
        st.Write(req.ResponseBody)
        st.SaveToFile(path, 2)
        st.Close()
        return true
    }
    return false
}
