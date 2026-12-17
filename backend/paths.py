"""Cross-mode path resolution for Dev (.venv) and Frozen Standalone Windows (.exe / PyInstaller)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

APP_DATA_FOLDER_NAME = "LoL Dynamic Build Assistant"


def is_frozen_bundle() -> bool:
    """Return True when running inside a PyInstaller standalone executable."""
    return bool(getattr(sys, "frozen", False))


def get_project_root() -> Path:
    if is_frozen_bundle():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_writable_data_dir() -> Path:
    """Return a guaranteed writable directory (safe even when installed in C:\\Program Files)."""
    if is_frozen_bundle():
        base = os.getenv("LOCALAPPDATA") or os.getenv("APPDATA")
        root = Path(base) / APP_DATA_FOLDER_NAME if base else (Path.home() / f".{APP_DATA_FOLDER_NAME}")
        root.mkdir(parents=True, exist_ok=True)
        return root
    dev_cache = Path(__file__).resolve().parent / "cache"
    dev_cache.mkdir(parents=True, exist_ok=True)
    return dev_cache


def get_cache_dir() -> Path:
    """Return writable cache directory for Data Dragon & Meta Builds."""
    if is_frozen_bundle():
        cache = get_writable_data_dir() / "cache"
        cache.mkdir(parents=True, exist_ok=True)
        return cache
    return get_writable_data_dir()


def get_user_config_path() -> Path:
    """Return path to local user settings JSON (stores optional Groq API key; never committed to git)."""
    if is_frozen_bundle():
        return get_writable_data_dir() / "config.json"
    return get_writable_data_dir() / "user_config.json"


def get_frontend_dist_dir() -> Path | None:
    """Locate compiled React frontend (frontend/dist) if bundled or pre-built."""
    candidates: list[Path] = []
    if is_frozen_bundle():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / "frontend_dist")
        candidates.append(Path(sys.executable).resolve().parent / "frontend_dist")
    candidates.append(Path(__file__).resolve().parent.parent / "frontend" / "dist")

    for cand in candidates:
        if cand.is_dir() and (cand / "index.html").is_file():
            return cand
    return None


def load_user_config() -> dict[str, Any]:
    path = get_user_config_path()
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def save_user_config(updates: dict[str, Any]) -> dict[str, Any]:
    path = get_user_config_path()
    current = load_user_config()
    current.update(updates)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return current


def get_effective_groq_api_key() -> str:
    """Return user-configured Groq API key (config.json overrides .env; empty string = disabled)."""
    cfg = load_user_config()
    if "groq_api_key" in cfg:
        return str(cfg.get("groq_api_key") or "").strip()
    return str(os.getenv("GROQ_API_KEY") or "").strip()


def mask_secret(key: str) -> str:
    cleaned = (key or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 10:
        return cleaned[:2] + "..." + cleaned[-2:]
    return f"{cleaned[:6]}...{cleaned[-4:]}"
