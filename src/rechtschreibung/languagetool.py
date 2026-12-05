"""LanguageTool, immer lokal (kein Text an externe Server): Server starten/stoppen/aufwaermen,
Pruefung mit den Filtern aus v1 und Anwenden der Korrekturen auf Text, Absaetze und HTML.

Filter (Schutz vor Fehlkorrekturen):
 - nur der erste Vorschlag; Eszett -> ss (nur bei de-CH)
 - keine Aenderungen an Strichen/Pfeilen (- – — →), keine Typografie-/Stil-Regeln
 - keine "Tippfehler"-Korrektur bei Abkuerzungen/Codes (Ziffern oder mehrere Grossbuchstaben, z. B. LAT8, AHO)
"""

import json
import re
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import htmlclip
from .paths import LT_DIR, SYSTEM
from .sysplat import plat
from .languages import BY_CODE

PORT = 8081
# 127.0.0.1 statt "localhost": sonst wird zuerst IPv6 versucht und es haengt bis zum Timeout
BASE = f"http://127.0.0.1:{PORT}/v2"
JAR = "languagetool-server.jar"

SKIP_CATEGORIES = {"TYPOGRAPHY", "STYLE", "REDUNDANCY", "COLLOQUIALISMS"}
_NOT_DASH = re.compile(r"[^-–—→]")
_ABBR = re.compile(r"\d|[A-ZÄÖÜ].*[A-ZÄÖÜ]")
# Nur ausdruecklich lokal: Proxy-Einstellungen des Systems nie verwenden
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class LTError(Exception):
    """str(e) ist ein Schluessel ('lt-missing', 'lt-nostart') oder ein Fehlertext."""


# ---------- Installation ----------
def find_jar() -> Path | None:
    if LT_DIR.is_dir():
        for p in LT_DIR.rglob(JAR):
            return p
    return None


def find_java() -> str | None:
    """Vom Installationsskript (LanguageTool-Installieren.ps1/.command) hinterlegter Pfad (Java 17+), sonst Suche."""
    try:
        p = (LT_DIR / "java.txt").read_text(encoding="utf-8-sig").strip()
        if p and Path(p).exists():
            return p
    except OSError:
        pass
    return plat.find_java()


def installed() -> bool:
    return bool(find_jar() and find_java())


# ---------- Server ----------
def server_up() -> bool:
    try:
        with _opener.open(BASE + "/languages", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


_started = 0.0
_lock = threading.Lock()


def start_server() -> bool:
    """Startet den Server unsichtbar, falls er nicht schon laeuft oder gerade startet. False = nicht installiert."""
    global _started
    with _lock:
        if server_up():
            return True
        jar, java = find_jar(), find_java()
        if not (jar and java):
            return False
        if time.time() - _started > 90:   # nicht mehrfach starten
            headless = [] if SYSTEM == "windows" else ["-Djava.awt.headless=true"]   # macOS: kein Dock-Symbol
            subprocess.Popen([java, "-Xmx768m", *headless, "-cp", str(jar), "org.languagetool.server.HTTPServer",
                              "--port", str(PORT)], cwd=str(jar.parent), creationflags=plat.NO_WINDOW,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _started = time.time()
        return True


def warm_up(lt_code: str, timeout: float = 90) -> None:
    """Im Hintergrund: Server starten, auf ihn warten und eine kleine Pruefung schicken.
    Die erste Pruefung nach dem Start dauert sonst 15-25 s (Woerterbuecher laden)."""
    def run():
        if not start_server():
            return
        end = time.time() + timeout
        while time.time() < end:
            if server_up():
                try:
                    _post("Test.", lt_code, 60)
                except Exception:
                    pass
                return
            time.sleep(2)
    threading.Thread(target=run, daemon=True).start()


def ensure_server(on_wait=None, timeout: float = 60) -> None:
    if server_up():
        return
    if not start_server():
        raise LTError("lt-missing")
    if on_wait:
        on_wait()
    end = time.time() + timeout
    while time.time() < end:
        time.sleep(1)
        if server_up():
            return
    raise LTError("lt-nostart")


def stop_server() -> None:
    """LanguageTool abgewaehlt -> RAM sofort freigeben."""
    plat.kill_processes(JAR)


# ---------- Pruefung ----------
def _post(text: str, lt_code: str, timeout: float = 20) -> dict:
    data = urllib.parse.urlencode({"language": lt_code, "text": text}).encode("utf-8")
    req = urllib.request.Request(BASE + "/check", data=data, headers={"Accept": "application/json"})
    try:
        with _opener.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise LTError(f"Status {e.code}: {e.read()[:200].decode('utf-8', 'replace')}") from None


def _utf16_to_index(text: str):
    """LanguageTool zaehlt Positionen in UTF-16-Einheiten (Java), Python in Zeichen (Emoji zaehlen doppelt)."""
    if all(ord(c) < 0x10000 for c in text):
        return lambda i: i
    table, u = [], 0
    for i, c in enumerate(text):
        table.extend([i] * (2 if ord(c) >= 0x10000 else 1))
    table.append(len(text))
    return lambda i: table[min(i, len(table) - 1)]


def check(text: str, corr_lang: str, on_wait=None) -> list[tuple[int, int, str]]:
    """Gefilterte Korrekturen [(Position, Laenge, Ersatz)]."""
    ensure_server(on_wait)
    data = _post(text, BY_CODE[corr_lang].lt_code)
    idx = _utf16_to_index(text)
    out = []
    for m in data.get("matches", []):
        reps = m.get("replacements") or []
        if not reps:
            continue
        a = idx(m["offset"])
        b = idx(m["offset"] + m["length"])
        orig = text[a:b]
        rep = reps[0].get("value", "")
        if corr_lang == "de-CH":
            rep = rep.replace("ß", "ss")
        rule = m.get("rule") or {}
        if (rule.get("category") or {}).get("id") in SKIP_CATEGORIES:
            continue
        if _NOT_DASH.sub("", orig) != _NOT_DASH.sub("", rep):
            continue                                   # Striche/Pfeile nicht veraendern
        if rule.get("issueType") == "misspelling" and _ABBR.search(orig):
            continue                                   # Abkuerzung/Code nicht "korrigieren"
        if rep == orig:
            continue
        out.append((a, b - a, rep))
    return out


def apply(text: str, matches) -> tuple[str, int]:
    """Korrekturen von hinten nach vorne anwenden, ueberlappende auslassen."""
    count, last = 0, len(text) + 1
    for off, ln, rep in sorted(matches, key=lambda m: m[0], reverse=True):
        if off + ln > last:
            continue
        text = text[:off] + rep + text[off + ln:]
        last = off
        count += 1
    return text, count


def correct_text(text: str, corr_lang: str, on_wait=None) -> tuple[str, int]:
    return apply(text, check(text, corr_lang, on_wait))


def correct_paragraphs(texts: list[str], corr_lang: str, on_wait=None) -> tuple[list[str], int]:
    """Word-Absaetze: alle in einem Aufruf (durch Leerzeilen getrennt), Korrekturen je Absatz anwenden."""
    joined, starts = "", []
    for t in texts:
        starts.append(len(joined))
        joined += t + "\n\n"
    matches = check(joined, corr_lang, on_wait)
    results, total = [], 0
    for s, t in zip(starts, texts):
        e = s + len(t)
        mine = [(o - s, l, r) for o, l, r in matches if o >= s and o + l <= e]
        new, c = apply(t, mine)
        results.append(new)
        total += c
    return results, total


_BLOCK_END = re.compile(r"(?i)^<(br\b|/p>|/div>|/li>|/h\d>|/tr>)")
_ENTITY = re.compile(r"(?i)&(#\d+|#x[0-9a-f]+|[a-z]+\d*);")


def correct_html(html: str, corr_lang: str, on_wait=None) -> tuple[str, int]:
    """Sichtbaren Text pruefen; Korrekturen nur innerhalb zusammenhaengender Textstellen (ohne Tags dazwischen)
    zurueck ins HTML schreiben. Tags bleiben unveraendert."""
    plain, pos_map = [], []   # pos_map[i] = (Start, Laenge) im HTML oder None (Zeilenumbruch aus Tag)
    pos, n = 0, len(html)
    while pos < n:
        ch = html[pos]
        if ch == "<":
            e = html.find(">", pos)
            e = n - 1 if e < 0 else e
            if _BLOCK_END.match(html[pos:e + 1]):
                plain.append("\n")
                pos_map.append(None)
            pos = e + 1
            continue
        if ch == "&":
            m = _ENTITY.match(html, pos)
            if m:
                ent = htmlclip.entity(m.group(0))
                for c in ent:   # meist 1 Zeichen
                    plain.append(c)
                    pos_map.append((pos, len(m.group(0))))
                pos = m.end()
                continue
        plain.append(ch)
        pos_map.append((pos, 1))
        pos += 1
    text = "".join(plain)
    count, last = 0, n + 1
    for off, ln, rep in sorted(check(text, corr_lang, on_wait), key=lambda m: m[0], reverse=True):
        if ln < 1:
            continue
        # alle Zeichen der Fundstelle muessen echter, zusammenhaengender Text sein
        ok, prev_end, first = True, None, None
        for i in range(off, off + ln):
            e = pos_map[i] if i < len(pos_map) else None
            if e is None or (prev_end is not None and e[0] != prev_end and e[0] + e[1] != prev_end):
                ok = False
                break
            if first is None:
                first = e[0]
            prev_end = e[0] + e[1]
        if not ok or prev_end > last:
            continue
        html = html[:first] + htmlclip.escape(rep) + html[prev_end:]
        last = first
        count += 1
    return html, count
