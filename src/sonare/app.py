"""Builds the app: services, state, pages and shortcuts."""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

from ardor import App

from sonare import instance, runtime
from sonare.automation import views as automation
from sonare.contacts import views as contacts
from sonare.desktop import Notifier, Tray
from sonare.diagnostics import views as diagnostics
from sonare.logs import views as logs
from sonare.settings import prefs
from sonare.state import Sonare
from sonare.storage import Store, data_dir
from sonare.telephony.engine import SipEngine
from sonare.telephony.models import OpenRequested
from sonare.tools import views as tools
from sonare.tools.panel import dashboard
from sonare.ui import history, home, manage, messages, views
from sonare.ui.keys import REGISTERED
from sonare.vault import Vault

_UI = Path(__file__).parent / 'ui'
_CSS_FILES = ('history', 'dialer', 'appearance', 'settings', 'people', 'home', 'panes', 'chat')
_PAGE_CSS = [(_UI / f'{name}.css').read_text(encoding='utf-8') for name in _CSS_FILES]


def media_folders(services: runtime.Runtime) -> list[Path]:
    """The recording folders the page may play: the default and the one chosen in Settings."""
    chosen = prefs.load(services.store).record_folder
    with contextlib.suppress(
        OSError
    ):  # without the folder, the player warns instead of the app failing to open
        services.recordings.mkdir(parents=True, exist_ok=True)
    return [f for f in (services.recordings, Path(chosen) if chosen else None) if f and f.is_dir()]


def build(services: runtime.Runtime) -> App[Sonare]:
    runtime.use(services)
    return App(
        Sonare(),
        pages={
            'home': home.home,
            'history': history.history,
            'contacts': contacts.contacts,
            'messages': messages.messages,
            'accounts': manage.accounts,
            'automation': automation.automation,
            'logs': logs.logs,
            'tools': tools.tools,
            'dashboard': dashboard,
            'settings': manage.settings,
        },
        layout=views.shell,
        title='Sonare',
        density='compact',
        toast_position='bottom-center',
        js=[(_UI / name).read_text() for name in ('keytones.js', 'homedrag.js')],
        css=[
            diagnostics.LADDER_CSS,
            views.SHELL_CSS,
            automation.FLOW_CSS,
            logs.LOGS_CSS,
            *_PAGE_CSS,
        ],
        media=media_folders(services),
        size=(1280, 800),
        min_size=(900, 600),
        keys=REGISTERED,
        on_start=Sonare.boot,
        on_close=Sonare.shutdown,
    )


def main() -> None:
    target = instance.take_target(sys.argv)
    engine, marker = SipEngine(), data_dir() / 'instance'
    server = instance.claim(marker, target, lambda text: engine.events.put(OpenRequested(text)))
    if server is None:
        return  # a Sonare is already open: the destination was handed to it
    if target:
        engine.events.put(OpenRequested(target))
    store = Store(data_dir() / 'sonare.db')
    services = runtime.Runtime(store, Vault(), engine)
    if not {'--web', '--screenshot'} & set(sys.argv):  # tray and notification: only with a window
        services.notifier = Notifier(engine.events.put)
        services.tray = Tray(engine.events.put, lambda: any(a.dnd for a in store.accounts()))
        services.notifier.start()
        services.tray.start()
    try:
        build(services).run()
    finally:
        for part in (services.tray, services.notifier):
            if part is not None:
                part.stop()
        instance.release(server, marker)
        services.engine.stop()
        services.store.close()
