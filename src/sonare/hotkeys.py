"""Global shortcuts: answer, hang up and show the window while another app has the keyboard.

Off by default. On Wayland a program cannot read keys meant for another window, so `start` fails
there and the option says so. Windows registers each shortcut itself (`RegisterHotKey`): pynput does
not match Ctrl+Alt+letter there, and this way no other key is read and the other app gets none.
"""

from __future__ import annotations

import ctypes
import logging
import sys
import threading
from ctypes import wintypes
from functools import partial
from typing import TYPE_CHECKING, Any, override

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


_MODIFIERS = 0x0001 | 0x0002 | 0x4000  # Alt, Ctrl, no repeat while held
_WM_HOTKEY, _WM_QUIT = 0x0312, 0x0012


def _user32() -> Any:
    windows: Any = ctypes  # `windll` exists only on Windows
    return windows.windll.user32


class _WindowsKeys(threading.Thread):
    """Windows hands a shortcut to the thread that registered it, so one thread does both."""

    def __init__(self, put: Callable[[Any], object]) -> None:
        super().__init__(name='hotkeys', daemon=True)
        self._put, self._ready, self._failed = put, threading.Event(), False

    @override
    def start(self) -> None:
        super().start()
        self._ready.wait()
        if self._failed:
            raise OSError('another program already uses one of the shortcuts')

    @override
    def run(self) -> None:
        user32 = _user32()
        actions = [action for action, _ in COMBOS.values()]
        for n, combo in enumerate(COMBOS):
            if not user32.RegisterHotKey(None, n, _MODIFIERS, ord(combo[-1].upper())):
                self._failed = True
                break  # the ones already registered go away with the thread
        self._ready.set()
        message = wintypes.MSG()
        while not self._failed and user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == _WM_HOTKEY:
                self._put(actions[message.wParam])

    def stop(self) -> None:
        _user32().PostThreadMessageW(self.native_id, _WM_QUIT, 0, 0)
        self.join(1)  # turned on again right away, the shortcuts must be free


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
            listener = self._new_listener()
            listener.start()
        except Exception:  # pynput raises backend-specific errors without a common base
            log.warning('global shortcuts unavailable', exc_info=True)
            return False
        self._listener = listener
        return True

    def _new_listener(self) -> Any:
        if sys.platform == 'win32':
            return _WindowsKeys(self._put)
        from pynput import keyboard

        return keyboard.GlobalHotKeys(
            {combo: partial(self._put, action) for combo, (action, _) in COMBOS.items()}
        )

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()
            self._listener = None
