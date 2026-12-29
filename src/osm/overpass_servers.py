"""
Eigene Overpass-Server (ohne Qt, einzeln testbar).

Gespeichert in overpass_servers.json im Studio-Ordner. Eigene Server werden
vor den freien Servern gefragt; mit "only_custom" ausschliesslich sie.
Fuer eigene (z. B. bezahlte) Server kann man mehr gleichzeitige Anfragen
erlauben, die freien Server bleiben bei hoechstens zwei.
"""

from __future__ import annotations

import json
from pathlib import Path

MAX_SERVERS = 5
MIN_WORKERS = 1
MAX_WORKERS = 8
DEFAULT_WORKERS = 2


def default_settings_path() -> Path:
    # Erst hier importiert: app_paths kann beim Import den Ordner umbenennen.
    from src.app_paths import APP_DIR

    return APP_DIR / "overpass_servers.json"


def default_settings() -> dict:
    return {"servers": [], "only_custom": False, "workers": DEFAULT_WORKERS}


def clean_url(text) -> str:
    """Eine Zeile pruefen: nur http(s)-Adressen, Leerzeichen raus. Ungueltig = ""."""

    if not isinstance(text, str):
        return ""
    url = text.strip()
    if not url or any(c.isspace() for c in url):
        return ""
    lower = url.lower()
    if not (lower.startswith("https://") or lower.startswith("http://")):
        return ""
    if len(url) > 500 or len(lower.split("://", 1)[1]) < 3:
        return ""
    return url


def parse_server_lines(text) -> tuple[list[str], list[str]]:
    """Text aus dem Dialog -> (gueltige Adressen, ungueltige Zeilen)."""

    good, bad = [], []
    for line in str(text or "").splitlines():
        if not line.strip():
            continue
        url = clean_url(line)
        if url:
            if url not in good:
                good.append(url)
        else:
            bad.append(line.strip())
    return good, bad


def sanitize_settings(raw) -> dict:

    result = default_settings()
    if not isinstance(raw, dict):
        return result

    servers = raw.get("servers")
    if isinstance(servers, list):
        cleaned = []
        for item in servers:
            url = clean_url(item)
            if url and url not in cleaned:
                cleaned.append(url)
        result["servers"] = cleaned[:MAX_SERVERS]

    if isinstance(raw.get("only_custom"), bool):
        result["only_custom"] = raw["only_custom"]

    workers = raw.get("workers")
    if isinstance(workers, int) and not isinstance(workers, bool):
        result["workers"] = max(MIN_WORKERS, min(MAX_WORKERS, workers))

    if not result["servers"]:
        result["only_custom"] = False

    return result


def load_settings(path=None) -> dict:

    path = Path(path) if path is not None else default_settings_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            return sanitize_settings(json.load(f))
    except (OSError, ValueError):
        return default_settings()


def save_settings(settings, path=None):

    path = Path(path) if path is not None else default_settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(sanitize_settings(settings), f, indent=2)


def server_list(settings, defaults) -> list[str]:
    """Reihenfolge der Server fuer einen Download: eigene zuerst."""

    settings = sanitize_settings(settings)
    servers = list(settings["servers"])
    if not settings["only_custom"]:
        for url in defaults:
            if url not in servers:
                servers.append(url)
    return servers


def parallel_requests(settings) -> int:
    """Gleichzeitige Kachel-Anfragen: mehr nur mit eigenem Server."""

    settings = sanitize_settings(settings)
    if settings["servers"]:
        return settings["workers"]
    return DEFAULT_WORKERS
