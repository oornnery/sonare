"""Where Sonare keeps the user data, and which profile is in use. Imports nothing from Sonare.

A profile is its own folder of data: accounts, settings, history, recordings. The default one is the
root folder itself; the others live in `profiles/<name>`.
"""

import os
import re
import sys
from functools import cache
from pathlib import Path

ASSETS = Path(__file__).with_name('assets')  # what the page and the window load: css, js, icons
DEFAULT_PROFILE = 'default'
PROFILE_NAME = re.compile(r'[A-Za-z0-9][\w.-]{0,31}')


def root_dir() -> Path:
    """The Sonare folder on each system, shared by every profile."""
    if sys.platform == 'win32':
        base = Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share')
    return base / 'sonare'


def own_command() -> list[str]:
    """How the system opens Sonare: the AppImage, the packaged Windows app or this Python."""
    appimage, mount = os.environ.get('APPIMAGE', ''), os.environ.get('APPDIR', '')
    # this Python is in a mount that goes away on exit; another app's AppImage may have started us
    if appimage and mount and Path(sys.executable).is_relative_to(mount):
        return [appimage]
    if sys.executable:
        return [sys.executable, '-m', 'sonare']
    # the packaged Windows app leaves `sys.executable` empty
    return [str(Path(sys.orig_argv[0]).absolute())]


def profiles() -> list[str]:
    """The default profile and the ones created, by name."""
    folder = root_dir() / 'profiles'
    found = (p.name for p in folder.iterdir() if p.is_dir()) if folder.is_dir() else ()
    return [DEFAULT_PROFILE, *sorted(n for n in found if PROFILE_NAME.fullmatch(n))]


@cache  # read once: the profile of this run does not change when the next one is chosen
def active_profile() -> str:
    """The profile in use; a missing or unknown name falls back to the default."""
    try:
        name = (root_dir() / 'profile').read_text(encoding='utf-8').strip()
    except OSError:
        return DEFAULT_PROFILE
    return name if name in profiles() else DEFAULT_PROFILE


def use_profile(name: str) -> None:
    """Makes `name` the profile of the next start, creating its folder. Raises `ValueError` for a
    name that is not letters, digits, dot, dash or underscore (up to 32)."""
    if name != DEFAULT_PROFILE:
        if not PROFILE_NAME.fullmatch(name):
            raise ValueError(name)
        (root_dir() / 'profiles' / name).mkdir(parents=True, exist_ok=True)
    root_dir().mkdir(parents=True, exist_ok=True)
    (root_dir() / 'profile').write_text(name, encoding='utf-8')


def data_dir() -> Path:
    """The data folder of the profile in use."""
    name = active_profile()
    return root_dir() if name == DEFAULT_PROFILE else root_dir() / 'profiles' / name
