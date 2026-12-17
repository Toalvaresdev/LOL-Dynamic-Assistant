"""Standalone PyInstaller entrypoint for LoL Dynamic Build Assistant backend sidecar."""

from __future__ import annotations

import multiprocessing
import socket
import sys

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

    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="warning",
        access_log=False,
    )


if __name__ == "__main__":
    main()
