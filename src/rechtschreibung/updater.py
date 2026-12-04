"""Update ueber GitHub-Releases (nur die installierte .exe, nur beim Start, still bei Fehlern/offline).

Installierte Versionen haengen nur von EINER festen Datei ab: update.json im neusten Release.
Sie beschreibt Version und Datei pro Plattform, z. B.
    {"version": "v2.1", "assets": {"windows": {"file": "Rechtschreibung.exe", "sha256": "..."}}}
Dateinamen, Paketierung oder weitere Plattformen koennen sich so spaeter aendern, ohne dass
installierte Geraete keine Updates mehr finden. update.json erzeugt der Build (GitHub Actions).

Ablauf: update.json laden -> Version neuer als APP_VERSION? -> Datei laden, SHA-256 pruefen ->
laufende .exe in *.old.exe umbenennen (unter Windows erlaubt) -> neue .exe an ihren Platz -> neu starten.
Die alte Datei wird beim naechsten Start geloescht."""

import hashlib
import json
import re
import urllib.request
from pathlib import Path

from . import APP_VERSION, REPO

MANIFEST_URL = f"https://github.com/{REPO}/releases/latest/download/update.json"
DOWNLOAD_URL = f"https://github.com/{REPO}/releases/download/{{version}}/{{file}}"
UA = {"User-Agent": "rechtschreibung-updater"}


def version_tuple(tag: str) -> tuple[int, ...]:
    m = re.search(r"v?(\d+(?:\.\d+)*)", tag or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def _get(url: str, timeout: float) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def parse_manifest(data: dict, platform: str) -> tuple[str, str, str] | None:
    """(Version, Download-URL, SHA-256), wenn update.json eine neuere Version fuer diese Plattform enthaelt."""
    version = str(data.get("version", ""))
    if version_tuple(version) <= version_tuple(APP_VERSION):
        return None
    asset = (data.get("assets") or {}).get(platform) or {}
    file, sha = asset.get("file", ""), str(asset.get("sha256", "")).lower()
    if not file or "/" in file or "\\" in file or not re.fullmatch(r"[0-9a-f]{64}", sha):
        return None
    return version, DOWNLOAD_URL.format(version=version, file=file), sha


def latest(platform: str, timeout: float = 15) -> tuple[str, str, str] | None:
    return parse_manifest(json.loads(_get(MANIFEST_URL, timeout).decode("utf-8")), platform)


def download_and_swap(url: str, sha256: str, exe: Path, timeout: float = 180) -> bool:
    """Neue Version laden, Pruefsumme kontrollieren und an die Stelle der laufenden .exe setzen."""
    data = _get(url, timeout)
    if hashlib.sha256(data).hexdigest() != sha256:
        return False   # unvollstaendig oder veraendert -> nie installieren
    new = exe.with_name(exe.stem + ".new" + exe.suffix)
    old = exe.with_name(exe.stem + ".old" + exe.suffix)
    new.write_bytes(data)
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
