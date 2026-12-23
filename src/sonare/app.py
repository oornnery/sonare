"""Builds the app: services, state, pages and shortcuts."""

from __future__ import annotations

import contextlib
import os
import subprocess  # nosec B404
import sys
import threading
from pathlib import Path

from ardor import App

from sonare import i18n, instance, runtime
from sonare.automation import views as automation
from sonare.contacts import views as contacts
from sonare.desktop import ArdorNotifier, ArdorTray, Notifier, Tray
from sonare.diagnostics import views as diagnostics
from sonare.hotkeys import Hotkeys
from sonare.logs import views as logs
from sonare.paths import DEFAULT_PROFILE, active_profile, root_dir
from sonare.settings import prefs
from sonare.state import Sonare
from sonare.storage import Store, data_dir
from sonare.telephony.engine import SipEngine
from sonare.telephony.models import OpenRequested
from sonare.tools import views as tools
from sonare.ui import history, home, manage, messages, views
from sonare.ui.keys import REGISTERED
from sonare.vault import Vault

_UI = Path(__file__).parent / 'ui'
EXIT_GUARD_S = 20  # longer than the engine's own stop timeout
_CSS_FILES = (
    'history',
    'dialer',
    'appearance',
    'settings',
    'people',
    'home',
    'panes',
    'chat',
    'narrow',
)
_JS_FILES = ('keytones', 'homedrag', 'flowdrag', 'player')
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
    tray = services.tray if isinstance(services.tray, ArdorTray) else None
    app = App(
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
            'settings': manage.settings,
        },
        layout=views.shell,
        title='Sonare',
        icon=_UI / ('icon.ico' if sys.platform == 'win32' else 'icon.png'),
        locale=i18n.current,  # numbers follow the interface language
        density='compact',
        toast_position='bottom-center',
        js=[(_UI / f'{name}.js').read_text(encoding='utf-8') for name in _JS_FILES],
        css=[
            diagnostics.LADDER_CSS,
            views.SHELL_CSS,
            automation.FLOW_CSS,
            logs.LOGS_CSS,
            *_PAGE_CSS,
        ],
        media=media_folders(services),
        size=(1280, 800),
        min_size=(360, 560),
        keys=REGISTERED,
        on_start=Sonare.boot,
        on_close=Sonare.shutdown,
        tray=tray.icon if tray else None,
    )
    if tray:
        tray.app = app
    return app


def start_desktop(services: runtime.Runtime) -> None:
    """The tray, the notifications and the global shortcuts: only with a window."""
    put, store = services.engine.events.put, services.store
    services.hotkeys = Hotkeys(put)
    if sys.platform == 'linux':
        services.tray, services.notifier = ArdorTray(put), ArdorNotifier(put)
        return
    services.notifier = Notifier(put)
    services.notifier.start()
    services.tray = Tray(put, lambda: any(a.dnd for a in store.accounts()))
    services.tray.start()


def relaunch_command() -> list[str]:
    """How to open Sonare again with the same options: through Python, or the packaged app's
    own executable. `main()` already took the `sip:` target out of `sys.argv`."""
    python = Path(sys.executable).stem.lower().startswith('python')
    return [sys.executable, *(['-m', 'sonare'] if python else []), *sys.argv[1:]]


def prepare_display() -> None:
    """Before a window opens: a clear message without a display, and no GPU on `offscreen`."""
    env = os.environ
    if env.get('QT_QPA_PLATFORM') == 'offscreen':
        # Chromium traps (SIGTRAP) on the offscreen platform while the GPU is on
        flags = env.get('QTWEBENGINE_CHROMIUM_FLAGS', '')
        if '--disable-gpu' not in flags.split():
            env['QTWEBENGINE_CHROMIUM_FLAGS'] = f'{flags} --disable-gpu'.strip()
        env.setdefault('QT_QUICK_BACKEND', 'software')
        return
    platforms = (env.get('QT_QPA_PLATFORM') or 'xcb').split(';')  # e.g. `wayland;xcb`
    needs_display = all(p.split(':')[0].startswith(('wayland', 'xcb')) for p in platforms)
    has_display = bool(env.get('DISPLAY', '') or env.get('WAYLAND_DISPLAY', ''))
    if sys.platform.startswith('linux') and needs_display and not has_display:
        raise SystemExit('Sonare: no display found. Run `sonare --web` to use it in a browser.')


def main() -> None:
    if not {'--web', '--screenshot', '--headless'} & set(sys.argv):
        prepare_display()  # Ardor sets up the headless modes itself
    target = instance.take_target(sys.argv)
    engine, marker = SipEngine(), root_dir() / 'instance'  # one Sonare at a time, any profile
    server = instance.claim(marker, target, lambda text: engine.events.put(OpenRequested(text)))
    if server is None:
        return  # a Sonare is already open: the destination was handed to it
    if target:
        engine.events.put(OpenRequested(target))
    store = Store(data_dir() / 'sonare.db')
    profile = active_profile()
    prefix = '' if profile == DEFAULT_PROFILE else f'profile:{profile}:'
    services = runtime.Runtime(store, Vault(prefix=prefix), engine)
    if not {'--web', '--screenshot'} & set(sys.argv):
        start_desktop(services)
    try:
        build(services).run()
    finally:
        # shortcut: a hung cleanup is cut after EXIT_GUARD_S, nothing unsaved is left by then
        guard = threading.Timer(EXIT_GUARD_S, os._exit, (0,))
        guard.daemon = True
        guard.start()
        for part in (services.tray, services.notifier, services.hotkeys):
            if part is not None:
                part.stop()
        instance.release(server, marker)
        if services.relaunch:  # before the slow stop: the exit guard must not cut it
            subprocess.Popen(relaunch_command(), start_new_session=True)  # noqa: S603  # nosec B603
        services.engine.stop()
        services.store.close()
