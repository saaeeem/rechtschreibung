"""Update ueber GitHub-Releases (nur die installierte .exe, nur beim Start, still bei Fehlern/offline).

Ablauf: neustes Release abfragen -> ist der Tag (z. B. v2.1) neuer als APP_VERSION, die .exe daneben
herunterladen und pruefen -> laufende .exe in *.old.exe umbenennen (unter Windows erlaubt) -> neue .exe an
ihren Platz -> neu starten. Die alte Datei wird beim naechsten Start geloescht."""

import json
import re
import urllib.request
from pathlib import Path

from . import APP_VERSION, REPO

API = f"https://api.github.com/repos/{REPO}/releases/latest"
UA = {"User-Agent": "rechtschreibung-updater", "Accept": "application/vnd.github+json"}
MIN_SIZE = 5_000_000   # eine echte .exe ist deutlich groesser; schuetzt vor Fehlerseiten


def version_tuple(tag: str) -> tuple[int, ...]:
    m = re.search(r"v?(\d+(?:\.\d+)*)", tag or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def latest(asset_name: str, timeout: float = 15) -> tuple[str, str] | None:
    """(Tag, Download-URL), wenn ein neueres Release mit passender Datei existiert, sonst None."""
    with urllib.request.urlopen(urllib.request.Request(API, headers=UA), timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    tag = data.get("tag_name", "")
    if version_tuple(tag) <= version_tuple(APP_VERSION):
        return None
    for a in data.get("assets", []):
        if a.get("name") == asset_name:
            return tag, a["browser_download_url"]
    return None


def download_and_swap(url: str, exe: Path, timeout: float = 120) -> bool:
    """Neue Version laden, pruefen und an die Stelle der laufenden .exe setzen. True bei Erfolg."""
    new = exe.with_name(exe.stem + ".new" + exe.suffix)
    old = exe.with_name(exe.stem + ".old" + exe.suffix)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA["User-Agent"]}),
                                timeout=timeout) as r:
        new.write_bytes(r.read())
    data = new.read_bytes()[:2]
    if data != b"MZ" or new.stat().st_size < MIN_SIZE:
        new.unlink(missing_ok=True)
        return False
    old.unlink(missing_ok=True)
    exe.rename(old)
    try:
        new.rename(exe)
    except OSError:
        old.rename(exe)   # zuruecksetzen
        return False
    return True


def cleanup(exe: Path) -> None:
    for suffix in (".old", ".new"):
        try:
            exe.with_name(exe.stem + suffix + exe.suffix).unlink(missing_ok=True)
        except OSError:
            pass
