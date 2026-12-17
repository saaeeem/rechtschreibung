"""Korrektur mit der Claude Code CLI (claude -p), Prompt und Auswertung der Antwort."""

import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .languages import BY_CODE

COUNT_HINT = (" Answer format: first line <<<TEXT>>>, then only the corrected text, then a separate line <<<ENDE>>>, "
              "then a separate line <<<FEHLER:n>>> where n is the number of corrected errors. Nothing else, no explanations.")


def build_prompt(corr_lang: str, extra: str = "") -> str:
    l = BY_CODE[corr_lang]
    return (f"Correct spelling, grammar and punctuation of the text. Language: {l.name_en} ({l.code}). {l.rule} "
            "Keep content, style, wording and the language of the text. "
            "Do not add hyphens, dashes or long dashes that are not in the original (e.g. 4G Router stays 4G Router), "
            "and do not replace existing dashes with other dash characters. "
            "Output only the corrected text, no comments, no explanation of the corrections, no quotation marks."
            + extra + COUNT_HINT)


# «Aufgabe an Claude» (Testmodus): gruendlicher und mit mehr Zeit als die Korrektur
TASK_EFFORT = "medium"
TASK_TIMEOUT = 300


# Laengenangabe in der Aufgabe: \S2 = ca. 2 Saetze, \W50 = ca. 50 Woerter. Auch \2S, \W 50 und /W50.
_LENGTH = re.compile(r"(?:\\[ \t]?(?:([SW])[ \t]?([1-9]\d{0,3})|([1-9]\d{0,3})[ \t]?([SW]))|/([SW])([1-9]\d{0,3}))"
                     r"(?![\w/]|\\(?![ \t]?(?:[SW][ \t]?\d|\d)))", re.IGNORECASE)


def split_length(task: str) -> tuple[str, dict[str, int]]:
    r"""'Was ist Strom? \S2' -> ('Was ist Strom?', {'S': 2}). Bei mehreren gleichen gilt die letzte.
    Darf direkt am Satzzeichen kleben ('Strom?\S2') und am Textende auch am Wort. Pfade (C:\S2, a\b\S2)
    und Einheiten (m/s2) bleiben unberuehrt."""
    found, out, pos = {}, "", 0
    for m in _LENGTH.finditer(task):
        out += task[pos:m.start()]
        pos = m.end()
        before = re.search(r"\S*$", out).group()   # was ohne Leerzeichen davor steht
        at_end = not task[pos:].strip()
        if before and (m.group(0)[0] == "/" or re.search(r"[:\\/]", before) or (before[-1].isalnum() and not at_end)):
            out += m.group(0)
            continue
        out = out.rstrip(" \t")
        found[(m.group(1) or m.group(4) or m.group(5)).upper()] = int(m.group(2) or m.group(3) or m.group(6))
    return ((out + task[pos:]).strip() if found else task), found


def build_task_prompt(corr_lang: str, length: dict[str, int] | None = None, image: bool = False) -> str:
    """Prompt fuer «Aufgabe an Claude»: Der Text ueber stdin bzw. das Bild ist die Aufgabenstellung."""
    source = ("The attached image shows a task (e.g. a question, exercise or diagram)." if image
              else "The input text is a task.")
    l = BY_CODE[corr_lang]
    names = {"S": "sentence", "W": "word"}
    parts = [f"{n} {names[k]}{'' if n == 1 else 's'}" for k, n in (length or {}).items()]
    size = (f"The solution must be about {' and about '.join(parts)} long in total. This length is mandatory and more "
            "important than completeness: count before you answer and shorten to the essential point if necessary. ") if parts else ""
    return (source + " Solve it and output only the solution, ready to be pasted. "
            f"Write the solution in {l.name_en} ({l.code}), whatever language the task is written in, "
            f"unless the task explicitly asks for another language. {l.rule} " + size +
            "No introduction, no explanations, no comments about the solution, no repetition of the task. "
            "Plain text without Markdown formatting and without code fences, unless the task asks for them. "
            "Answer format: first line <<<TEXT>>>, then only the solution, then a separate line <<<ENDE>>>. Nothing else.")


def extract_result(out: str) -> tuple[str, int]:
    """Nur den Text zwischen <<<TEXT>>> und <<<ENDE>>> verwenden (Claude haengt sonst manchmal Erklaerungen an)."""
    count = -1
    m = re.search(r"<<<FEHLER:\s*(\d+)\s*>>>", out)
    if m:
        count = int(m.group(1))
        out = out.replace(m.group(0), "").rstrip("\r\n \t")
    p = out.find("<<<ENDE>>>")
    if p >= 0:
        out = out[:p].rstrip("\r\n \t")
    p = out.find("<<<TEXT>>>")
    if p >= 0:
        out = re.sub(r"^[ \t]*\r?\n?", "", out[p + len("<<<TEXT>>>"):], count=1)
    out = re.sub(r"(?s)^\s*```(?:html)?\r?\n(.*)\r?\n```\s*$", r"\1", out)  # evtl. Codeblock entfernen
    return out, count


def claude_candidates(home: Path, env: dict) -> list[Path]:
    """Uebliche Installationsorte der Claude Code CLI. Programme, die nicht aus dem Terminal gestartet
    werden (Autostart, Finder), kennen den PATH der Shell nicht - darum feste Orte zuerst."""
    c = [home / ".local" / "bin" / "claude.exe", home / ".local" / "bin" / "claude"]
    if env.get("APPDATA"):
        c.append(Path(env["APPDATA"]) / "npm" / "claude.cmd")
    c += [home / ".claude" / "local" / "claude", Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude"),
          home / ".npm-global" / "bin" / "claude"]
    return c


def find_claude() -> str | None:
    home = Path.home()
    for p in claude_candidates(home, os.environ):
        if p.is_file():
            return str(p)
    found = shutil.which("claude")
    if found:
        return found
    # Claude-Desktop-App bringt eine eigene claude.exe mit (neuste verwenden)
    data = Path(os.environ.get("LOCALAPPDATA", "")) / "Claude-Data"
    if os.environ.get("LOCALAPPDATA") and data.is_dir():
        exes = sorted(data.rglob("claude.exe"), key=lambda p: p.stat().st_mtime, reverse=True)
        if exes:
            return str(exes[0])
    return None


class ClaudeError(Exception):
    pass


def _run_claude(args: list[str], data: bytes, timeout: int, model: str, effort: str) -> subprocess.CompletedProcess:
    exe = find_claude()
    if not exe:
        raise ClaudeError("claude-missing")
    cwd = Path(tempfile.gettempdir()) / "rs_claude"
    cwd.mkdir(exist_ok=True)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    return subprocess.run(
        [exe, "-p", *args, "--model", model, "--effort", effort, "--tools", "", "--strict-mcp-config",
         "--setting-sources", "", "--no-session-persistence"],
        input=data, capture_output=True, cwd=cwd, timeout=timeout, creationflags=flags)


def image_message(png: bytes, prompt: str) -> bytes:
    """Eine Benutzernachricht mit Prompt und Bild im Format stream-json (eine Zeile)."""
    content = [{"type": "text", "text": prompt},
               {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                            "data": base64.b64encode(png).decode("ascii")}}]
    return (json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n").encode("ascii")


def parse_stream(out: str) -> str:
    """Antworttext aus der Ausgabe von --output-format stream-json (Zeile mit type=result)."""
    for line in reversed(out.splitlines()):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("type") == "result":
            res = str(d.get("result") or "").strip()
            if d.get("is_error") or not res:
                raise ClaudeError(f"{d.get('subtype', 'error')}: {res[:500]}")
            return res
    raise ClaudeError("task-empty")


def call_claude_image(png: bytes, prompt: str, timeout: int, effort: str, model: str = "sonnet") -> str:
    """Wie call_claude, aber mit einem Bild. Es geht ueber stdin, ohne Temp-Datei und ohne Werkzeuge."""
    r = _run_claude(["--input-format", "stream-json", "--output-format", "stream-json", "--verbose"],
                    image_message(png, prompt), timeout, model, effort)
    out = r.stdout.decode("utf-8", "replace")
    if r.returncode != 0 and '"type":"result"' not in out:
        raise ClaudeError(f"Exit {r.returncode}: {r.stderr.decode('utf-8', 'replace').strip()[:500]}")
    return parse_stream(out)


def call_claude(text: str, prompt: str, timeout: int = 120, model: str = "sonnet", effort: str = "low") -> str:
    r = _run_claude([prompt], text.encode("utf-8"), timeout, model, effort)
    out = r.stdout.decode("utf-8", "replace").rstrip("\r\n")
    if r.returncode != 0 or not out.strip():
        err = (out or r.stderr.decode("utf-8", "replace")).strip()
        raise ClaudeError(f"Exit {r.returncode}: {err[:500]}")
    return out
