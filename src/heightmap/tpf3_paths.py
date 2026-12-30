"""
Findet den heightmaps-Ordner von Transport Fever 3 im Userdata-Verzeichnis.

Steam-App-ID von TPF3: 3493540. Der Userdata-Ordner liegt nicht immer unter
"C:/Program Files (x86)/Steam" - bei einem Nutzer z.B. auf
"D:/Steam/userdata/<Nummer>/3493540/local". Deshalb wird zuerst der in der
Windows-Registry eingetragene Steam-Pfad gesucht, dann typische Orte auf
allen Laufwerken. Ergebnis ist nur ein Vorschlag fuer den Speichern-Dialog,
der Nutzer kann jederzeit einen anderen Ordner waehlen.
"""

from __future__ import annotations

import os
import string
from pathlib import Path

TPF3_STEAM_APP_ID = "3493540"

# Windows-Laufwerkstypen (GetDriveTypeW): nur feste und Wechsel-Laufwerke
# durchsuchen. Netzlaufwerke (4) und CD/DVD (5) nicht - ein getrenntes
# Netzlaufwerk laesst jede Pruefung bis zum Zeitlimit haengen, das waren bei
# einem Nutzer mehrere Minuten bis zum Speichern-Dialog.
_DRIVE_REMOVABLE = 2
_DRIVE_FIXED = 3

# Einmal gefundener Ordner wird fuer die Sitzung gemerkt.
_found_cache: list[Path] = []


def _local_drive_letters(get_mask=None, get_type=None) -> list[str]:
    """Buchstaben der lokalen Laufwerke (ohne Netz- und CD-Laufwerke).

    get_mask/get_type nur fuer Tests; unter Windows kommen sie aus kernel32.
    Fehlt beides (kein Windows), gibt es keine Laufwerke.
    """

    if get_mask is None or get_type is None:
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            get_mask = kernel32.GetLogicalDrives
            get_type = kernel32.GetDriveTypeW
        except Exception:
            return []

    try:
        mask = int(get_mask())
    except Exception:
        return []

    letters = []
    for i, letter in enumerate(string.ascii_uppercase):
        if not mask & (1 << i):
            continue
        try:
            kind = int(get_type(f"{letter}:\\"))
        except Exception:
            continue
        if kind in (_DRIVE_FIXED, _DRIVE_REMOVABLE):
            letters.append(letter)
    return letters


def _registry_steam_root() -> list[Path]:

    try:
        import winreg  # nur unter Windows vorhanden

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"
        ) as key:
            value, _ = winreg.QueryValueEx(key, "SteamPath")
            return [Path(value)]
    except Exception:
        return []


def _steam_roots(drive_letters=None) -> list[Path]:

    roots: list[Path] = []

    # Typische Orte auf den lokalen Laufwerken (Windows)
    if drive_letters is None:
        drive_letters = _local_drive_letters() if os.name == "nt" else []

    if drive_letters:
        for letter in drive_letters:
            drive = Path(f"{letter}:/")
            for sub in ("Steam", "Program Files (x86)/Steam", "Program Files/Steam"):
                roots.append(drive / sub)

    # Linux / macOS
    home = Path.home()
    roots.append(home / ".local/share/Steam")
    roots.append(home / ".steam/steam")
    roots.append(home / "Library/Application Support/Steam")

    return roots


def _other_store_folders() -> list[Path]:
    """GOG und Epic: gleicher Userdata-Ordner unter AppData/Roaming."""

    folders: list[Path] = []

    appdata = os.environ.get("APPDATA")

    if appdata:
        folders.append(Path(appdata) / "Transport Fever 3" / "heightmaps")

    folders.append(
        Path.home() / "Library/Application Support/Transport Fever 3/heightmaps"
    )
    folders.append(Path.home() / ".local/share/Transport Fever 3/heightmaps")

    return folders


def _heightmaps_in_roots(roots, seen: set[str]) -> list[Path]:

    found: list[Path] = []

    for root in roots:

        key = str(root).lower()

        if key in seen:
            continue

        seen.add(key)

        userdata = root / "userdata"

        try:
            if not userdata.is_dir():
                continue

            for candidate in userdata.glob(
                f"*/{TPF3_STEAM_APP_ID}/local/heightmaps"
            ):
                if candidate.is_dir():
                    found.append(candidate)
        except OSError:
            continue

    return found


def find_tpf3_heightmaps_folder() -> Path | None:
    """Gibt den heightmaps-Ordner zurueck, sonst None. Bei mehreren
    Steam-Konten gewinnt der zuletzt veraenderte Ordner.

    Reihenfolge: gemerktes Ergebnis, Steam-Pfad aus der Registry, erst wenn
    dort nichts liegt die typischen Orte auf den lokalen Laufwerken."""

    for cached in _found_cache:
        try:
            if cached.is_dir():
                return cached
        except OSError:
            pass
    _found_cache.clear()

    seen: set[str] = set()

    found = _heightmaps_in_roots(_registry_steam_root(), seen)

    if not found:
        found = _heightmaps_in_roots(_steam_roots(), seen)

    for folder in _other_store_folders():
        try:
            if folder.is_dir():
                found.append(folder)
        except OSError:
            continue

    if not found:
        return None

    result = max(found, key=lambda p: p.stat().st_mtime)
    _found_cache.append(result)
    return result
