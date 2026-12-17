"""Standalone PyInstaller entrypoint for LoL Dynamic Build Assistant backend sidecar."""

from __future__ import annotations

import logging
import multiprocessing
import os
import socket
import sys

# Fix PyInstaller --noconsole mode where sys.stdout / sys.stderr are None
# (prevents uvicorn's ColourizedFormatter from crashing with "'NoneType' object has no attribute 'isatty'").
if sys.stdout is None or sys.stderr is None:
    try:
        from backend.paths import get_writable_data_dir

        _log_path = get_writable_data_dir() / "backend.log"
        _log_file = open(_log_path, "a", encoding="utf-8", buffering=1)
    except Exception:
        _log_file = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = _log_file
    if sys.stderr is None:
        sys.stderr = _log_file

import uvicorn

from backend.main import app


def _is_port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def main() -> None:
    multiprocessing.freeze_support()
    host = "127.0.0.1"
    port = 8000

    # If another instance of the backend is already running on port 8000, exit cleanly
    if _is_port_open(host, port):
        sys.exit(0)

    # Pass log_config=None & use_colors=False so Uvicorn never invokes isatty() in windowed mode
    logging.getLogger("uvicorn.error").setLevel(logging.WARNING)
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_config=None,
        use_colors=False,
        access_log=False,
    )


if __name__ == "__main__":
    main()
