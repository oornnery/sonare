"""Where Sonare keeps the user data. Imports nothing from Sonare."""

import os
import sys
from pathlib import Path


def data_dir() -> Path:
    """The user data directory on each system."""
    if sys.platform == 'win32':
        base = Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share')
    return base / 'sonare'
