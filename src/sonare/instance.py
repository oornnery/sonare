"""A single Sonare window per user, and the handoff of `sip:`/`tel:` to the one already open.

The first instance listens on 127.0.0.1 at a free port and writes the port to a file. The second
reads the port, hands over the destination and exits. What arrives through the socket only fills
the dialer: it never dials.
"""

from __future__ import annotations

import contextlib
import os
import secrets
import socket
import threading
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

SCHEMES = ('sip:', 'sips:', 'tel:', 'callto:')
MAX_TARGET = 256  # bytes accepted from another instance
TIMEOUT_S = 1.0


def take_target(argv: list[str]) -> str:
    """Removes from `argv` the destination passed by the system (`sonare sip:1002@pbx`) and
    returns it."""
    for arg in argv[1:]:
        if arg.lower().startswith(SCHEMES):
            argv.remove(arg)
            return arg[:MAX_TARGET]
    return ''


def claim(marker: Path, target: str, on_target: Callable[[str], None]) -> socket.socket | None:
    """Becomes the main instance and returns the socket, or hands `target` to the one that exists
    (None)."""
    if _hand_over(marker, target):
        return None
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(('127.0.0.1', 0))
    server.listen()
    marker.parent.mkdir(parents=True, exist_ok=True)
    token = secrets.token_hex(16)
    marker.unlink(missing_ok=True)
    with os.fdopen(os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as file:
        file.write(f'{server.getsockname()[1]} {token}')  # 0600: only the user proves the secret
    threading.Thread(
        target=_serve, args=(server, token, on_target), name='sonare-instance', daemon=True
    ).start()
    return server


def release(server: socket.socket, marker: Path) -> None:
    server.close()
    marker.unlink(missing_ok=True)


def _hand_over(marker: Path, target: str) -> bool:
    try:
        port, token = marker.read_text(encoding='utf-8').split()
        with socket.create_connection(('127.0.0.1', int(port)), timeout=TIMEOUT_S) as peer:
            peer.sendall(f'{token} {target}'.encode())
            peer.shutdown(socket.SHUT_WR)
            return peer.recv(len(token)) == token.encode()  # only Sonare knows the secret
    except OSError, ValueError:
        return False  # no file, a stale file or nobody listening: this one is the main instance


def _serve(server: socket.socket, token: str, on_target: Callable[[str], None]) -> None:
    while True:
        try:
            peer, _ = server.accept()
        except OSError:
            return  # socket closed: Sonare is exiting
        with peer, contextlib.suppress(OSError, UnicodeDecodeError):
            peer.settimeout(TIMEOUT_S)
            hello, _, target = peer.recv(MAX_TARGET + len(token) + 1).decode().partition(' ')
            if secrets.compare_digest(hello, token):
                peer.sendall(token.encode())
                on_target(target)
