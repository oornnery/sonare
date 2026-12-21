"""Global shortcuts: answer, hang up and show the window while another app has the keyboard.

Off by default. On Wayland a program cannot read keys meant for another window, so `start` fails
there and the option says so.
"""

from __future__ import annotations

import logging
from functools import partial
from typing import TYPE_CHECKING, Any

from sonare.desktop import DesktopAction

if TYPE_CHECKING:
    from collections.abc import Callable

log = logging.getLogger(__name__)
# pynput combination -> (action, how the user reads it)
COMBOS: dict[str, tuple[DesktopAction, str]] = {
    '<ctrl>+<alt>+a': (DesktopAction('answer'), 'Ctrl+Alt+A'),
    '<ctrl>+<alt>+h': (DesktopAction('hangup'), 'Ctrl+Alt+H'),
    '<ctrl>+<alt>+s': (DesktopAction('show'), 'Ctrl+Alt+S'),
}


class Hotkeys:
    def __init__(self, put: Callable[[Any], object]) -> None:
        self._put = put
        self._listener: Any = None

    @property
    def running(self) -> bool:
        return self._listener is not None

    def start(self) -> bool:
        """Starts listening; False when the system does not allow it (Wayland, no display)."""
        if self.running:
            return True
        try:
            from pynput import keyboard

            listener = keyboard.GlobalHotKeys(
                {combo: partial(self._put, action) for combo, (action, _) in COMBOS.items()}
            )
            listener.start()
        except Exception:  # pynput raises backend-specific errors without a common base
            log.warning('global shortcuts unavailable', exc_info=True)
            return False
        self._listener = listener
        return True

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None
