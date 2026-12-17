"""Korrektur mit der Claude Code CLI (claude -p), Prompt und Auswertung der Antwort."""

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


# Laengenangabe in der Aufgabe: \S2 = ca. 2 Saetze, \W50 = ca. 50 Woerter. Nur als eigenes Wort,
# damit Pfade wie C:\S2\x unberuehrt bleiben.
_LENGTH = re.compile(r"[ \t]*(?<!\S)\\([SW])([1-9]\d{0,3})(?![\w\\/])", re.IGNORECASE)


def split_length(task: str) -> tuple[str, dict[str, int]]:
    r"""'Was ist Strom? \S2' -> ('Was ist Strom?', {'S': 2}). Bei mehreren gleichen gilt die letzte."""
    found = {m.group(1).upper(): int(m.group(2)) for m in _LENGTH.finditer(task)}
    return (_LENGTH.sub("", task).strip() if found else task), found


def build_task_prompt(corr_lang: str, length: dict[str, int] | None = None) -> str:
    """Prompt fuer «Aufgabe an Claude»: Der Text ueber stdin ist die Aufgabenstellung."""
    l = BY_CODE[corr_lang]
    names = {"S": "sentence", "W": "word"}
    parts = [f"{n} {names[k]}{'' if n == 1 else 's'}" for k, n in (length or {}).items()]
    size = f"The solution must be about {' and about '.join(parts)} long in total. " if parts else ""
    return ("The input text is a task. Solve it and output only the solution, ready to be pasted. "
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


def call_claude(text: str, prompt: str, timeout: int = 120, model: str = "sonnet", effort: str = "low") -> str:
    exe = find_claude()
    if not exe:
        raise ClaudeError("claude-missing")
    cwd = Path(tempfile.gettempdir()) / "rs_claude"
    cwd.mkdir(exist_ok=True)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    r = subprocess.run(
        [exe, "-p", prompt, "--model", model, "--effort", effort, "--tools", "", "--strict-mcp-config",
         "--setting-sources", "", "--no-session-persistence"],
        input=text.encode("utf-8"), capture_output=True, cwd=cwd, timeout=timeout, creationflags=flags)
    out = r.stdout.decode("utf-8", "replace").rstrip("\r\n")
    if r.returncode != 0 or not out.strip():
        err = (out or r.stderr.decode("utf-8", "replace")).strip()
        raise ClaudeError(f"Exit {r.returncode}: {err[:500]}")
    return out
