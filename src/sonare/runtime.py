"""The services the handlers use: database, vault and SIP engine.

The Ardor state is copied at every event, so the services live here and not in a state field.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from sonare.journal import Journal
from sonare.storage import data_dir

if TYPE_CHECKING:
    from pathlib import Path

    from sonare.desktop import ArdorNotifier, ArdorTray, Notifier, Tray
    from sonare.hotkeys import Hotkeys
    from sonare.storage import Store
    from sonare.telephony.engine import SipEngine
    from sonare.vault import Vault


@dataclass
class Runtime:
    store: Store
    vault: Vault
    engine: SipEngine
    journal: Journal = field(default_factory=Journal)
    recordings: Path = field(default_factory=lambda: data_dir() / 'recordings')
    notifier: Notifier | ArdorNotifier | None = (
        None  # system notification and tray: native app only
    )
    tray: Tray | ArdorTray | None = None
    relaunch: bool = False  # the profile changed: `main` opens Sonare again after closing
    hotkeys: Hotkeys | None = None  # global shortcuts: started only when the option is on


_current: Runtime | None = None


def use(runtime: Runtime) -> None:
    global _current
    _current = runtime


def rt() -> Runtime:
    if _current is None:
        raise RuntimeError('runtime.use() was not called yet')
    return _current
