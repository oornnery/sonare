"""Start with the system: a .desktop in the Linux autostart or the user Run key on Windows."""

from __future__ import annotations

import os
import sys
from contextlib import suppress
from pathlib import Path

NAME = 'Sonare'
RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'


def supported() -> bool:
    return sys.platform == 'win32' or sys.platform.startswith('linux')  # macOS: not yet


def command() -> list[str]:
    """What the system runs: the frozen executable, or this Python with `-m sonare`."""
    if getattr(sys, 'frozen', False):
        return [sys.executable]
    exe = Path(sys.executable)
    if sys.platform == 'win32' and (exe.parent / 'pythonw.exe').exists():
        exe = exe.parent / 'pythonw.exe'  # no console window
    return [str(exe), '-m', 'sonare']


def _desktop_file() -> Path:
    base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return base / 'autostart' / 'sonare.desktop'


def _quoted(args: list[str]) -> str:
    return ' '.join(
        f'"{a}"' if ' ' in a else a for a in args
    )  # the .desktop Exec uses double quotes


def enabled() -> bool:
    if sys.platform == 'win32':
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, NAME)
        except OSError:
            return False
        return True
    return supported() and _desktop_file().is_file()


def set_enabled(on: bool) -> None:
    """Turns on or off. Raises `OSError` if the system does not allow it or it is unsupported."""
    if not supported():
        raise OSError(NAME)
    if sys.platform == 'win32':
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if on:
                winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, _quoted(command()))
            else:
                with suppress(FileNotFoundError):
                    winreg.DeleteValue(key, NAME)
        return
    path = _desktop_file()
    if on:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f'[Desktop Entry]\nType=Application\nName={NAME}\nExec={_quoted(command())}\n'
            'X-GNOME-Autostart-enabled=true\n',
            encoding='utf-8',
        )
    else:
        path.unlink(missing_ok=True)
