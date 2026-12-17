"""Update ueber GitHub-Releases (nur die installierte .exe bzw. .app, nur beim Start, still bei Fehlern/offline).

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
import shutil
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


# ---------- Vorabversionen (nur auf Wunsch, Knopf im Einstellungsfenster) ----------
RELEASES_API = f"https://api.github.com/repos/{REPO}/releases?per_page=30"


def pick_prerelease(releases: list) -> str | None:
    """Tag der neusten veroeffentlichten Vorabversion (Pre-release, kein Entwurf), die neuer ist als APP_VERSION.
    Das automatische Update beim Start beachtet nur «latest» und bleibt davon unberuehrt."""
    best = None
    for r in releases or []:
        if not isinstance(r, dict) or not r.get("prerelease") or r.get("draft"):
            continue
        tag = str(r.get("tag_name", ""))
        names = {a.get("name") for a in r.get("assets") or [] if isinstance(a, dict)}
        if "update.json" not in names or version_tuple(tag) <= version_tuple(APP_VERSION):
            continue
        if best is None or version_tuple(tag) > version_tuple(best):
            best = tag
    return best


def latest_prerelease(platform: str, timeout: float = 15) -> tuple[str, str, str] | None:
    """(Version, Download-URL, SHA-256) der neusten Vorabversion, None wenn keine neuere vorhanden ist.
    Gleiche Pruefung wie beim normalen Update: update.json des Releases, SHA-256 beim Download."""
    tag = pick_prerelease(json.loads(_get(RELEASES_API, timeout).decode("utf-8")))
    if not tag:
        return None
    data = json.loads(_get(DOWNLOAD_URL.format(version=tag, file="update.json"), timeout).decode("utf-8"))
    found = parse_manifest(data, platform)
    return found if found and found[0] == tag else None


def sibling(target: Path, tag: str) -> Path:
    """Rechtschreibung.exe -> Rechtschreibung.old.exe, Rechtschreibung.app -> Rechtschreibung.old.app"""
    return target.with_name(target.stem + "." + tag + target.suffix)


def download_and_swap(url: str, sha256: str, exe: Path, timeout: float = 180) -> bool:
    """Neue Version laden, Pruefsumme kontrollieren und an die Stelle der laufenden Anwendung setzen.
    exe = .exe (Windows) oder .app-Paket (macOS, Download ist ein Zip)."""
    data = _get(url, timeout)
    if hashlib.sha256(data).hexdigest() != sha256:
        return False   # unvollstaendig oder veraendert -> nie installieren
    if exe.suffix == ".app":
        return _swap_app(data, exe)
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


def _swap_app(data: bytes, app: Path) -> bool:
    """macOS: Zip mit Rechtschreibung.app entpacken (ditto behaelt Symlinks und Signatur) und das laufende
    Paket ersetzen. Die laufende Anwendung darf verschoben werden, sie laeuft bis zum Neustart weiter."""
    import subprocess
    import tempfile
    work = Path(tempfile.mkdtemp(prefix="rs-update-"))
    try:
        z = work / "update.zip"
        z.write_bytes(data)
        subprocess.run(["/usr/bin/ditto", "-x", "-k", str(z), str(work / "x")], check=True, timeout=120)
        found = list((work / "x").glob("*.app"))
        if len(found) != 1 or not (found[0] / "Contents" / "MacOS").is_dir():
            return False
        new, old = sibling(app, "new"), sibling(app, "old")
        for p in (new, old):
            shutil.rmtree(p, ignore_errors=True)
        shutil.move(str(found[0]), str(new))
        subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", str(new)], timeout=60)
        app.rename(old)
        try:
            new.rename(app)
        except OSError:
            old.rename(app)   # zuruecksetzen
            return False
        return True
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        shutil.rmtree(work, ignore_errors=True)


def cleanup(exe: Path) -> None:
    """Reste eines Updates entfernen (*.old/*.new, bei macOS Ordner)."""
    for tag in ("old", "new"):
        p = sibling(exe, tag)
        try:
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)
        except OSError:
            pass
