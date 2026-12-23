"""System tray and notifications.

On Linux the tray is Ardor's (`ArdorTray`); elsewhere `Tray`, as Ardor has none on macOS. Each talks
to the app only through the engine event queue (`DesktopAction`), like everything else that comes
from outside.
Without a notification or tray server they turn off quietly and note it in the log once.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from ardor import MenuCheck, MenuItem, MenuSeparator
from ardor import Tray as TrayIcon

from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from ardor import App, TrayEntry

log = logging.getLogger(__name__)
ICON = Path(__file__).parent / 'ui' / 'icon.png'  # the app icon, also in the tray and notifications
CLEAR_S = 0.5  # what the last notifications get to leave the screen when Sonare quits


@dataclass(frozen=True)
class DesktopAction:
    """A request from the tray, a notification or a global shortcut."""

    name: Literal['show', 'answer', 'hangup', 'reject', 'dnd', 'quit']
    ref: str = ''


class ArdorTray:
    """Tray icon through Ardor (Linux): `icon` goes to `App(tray=)`, which redraws the menu."""

    def __init__(self, put: Callable[[Any], object]) -> None:
        # functions, not methods: Ardor calls a method with the app state as `self`
        def show(_state: Any) -> None:
            put(DesktopAction('show'))

        def dnd(_state: Any) -> None:
            put(DesktopAction('dnd'))

        def leave(_state: Any) -> None:
            put(DesktopAction('quit'))

        def menu(state: Any) -> Iterable[TrayEntry]:
            silent = any(v.account.dnd for v in state.accounts)
            usable = silent or any(v.account.enabled for v in state.accounts)
            return (
                MenuItem(t('Open Sonare'), show),
                MenuCheck(t('Do not disturb'), checked=silent, on_change=dnd, disabled=not usable),
                MenuSeparator(),
                MenuItem(t('Quit'), leave),
            )

        self.app: App[Any] | None = None
        self.icon = TrayIcon(str(ICON), tooltip='Sonare', menu=menu)

    @property
    def running(self) -> bool:
        # shortcut: Ardor keeps this in its session only; use its public name when there is one
        session = self.app._session if self.app is not None else None
        return session is not None and session.tray_on is True

    def refresh(self) -> None:
        """Ardor compares the menu after every event."""

    def stop(self) -> None:
        """Ardor takes it down with the window."""


class Notifier:
    """Incoming call notification, with Answer and Reject."""

    def __init__(self, put: Callable[[Any], object]) -> None:
        self._put = put
        self._ids: dict[str, str] = {}  # call ref -> notification id
        self._loop: asyncio.AbstractEventLoop | None = None
        self._notifier: Any = None

    def start(self) -> None:
        try:
            from desktop_notifier import DesktopNotifier, Icon
        except ImportError as exc:
            log.info('notifications off: %s', exc)
            return
        self._notifier = DesktopNotifier(app_name='Sonare', app_icon=Icon(path=ICON))
        self._loop = asyncio.new_event_loop()
        threading.Thread(target=self._loop.run_forever, name='notifier', daemon=True).start()

    def incoming(self, ref: str, caller: str, account: str) -> None:
        if self._loop is None:
            return
        self._run(self._send(ref, caller, account))

    def message(self, title: str, text: str) -> bool:
        """A simple notification (the Notify step of scripts); False without notifications."""
        if self._loop is None:
            return False
        self._run(self._notifier.send(title=title, message=text))
        return True

    def clear(self, ref: str) -> None:
        shown = self._ids.pop(ref, None)
        if shown is not None and self._loop is not None:
            self._run(self._notifier.clear(shown))

    def stop(self) -> None:
        if self._loop is not None:
            for ref in tuple(self._ids):  # a call that was ringing: its buttons would do nothing
                self.clear(ref)
            self._loop.call_soon_threadsafe(self._loop.call_later, CLEAR_S, self._loop.stop)
            self._loop = None

    async def _send(self, ref: str, caller: str, account: str) -> None:
        from desktop_notifier import Button, Urgency

        put = self._put
        self._ids[ref] = await self._notifier.send(
            title=t('Call from {who}', who=caller),
            message=t('On {account}', account=account) if account else t('Incoming call'),
            urgency=Urgency.Critical,
            buttons=[
                Button(t('Answer'), on_pressed=lambda: put(DesktopAction('answer', ref))),
                Button(t('Decline'), on_pressed=lambda: put(DesktopAction('reject', ref))),
            ],
            on_clicked=lambda: put(DesktopAction('show')),
        )

    def _run(self, coro: Any) -> None:
        loop = self._loop
        if loop is None:
            coro.close()
            return
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        future.add_done_callback(_log_failure)


def _log_failure(future: Any) -> None:
    if future.exception() is not None:
        log.warning('notification not sent: %s', future.exception())


class Tray:
    """Tray icon: Open, Do not disturb on all accounts and Quit."""

    def __init__(self, put: Callable[[Any], object], dnd_on: Callable[[], bool]) -> None:
        self._put = put
        self._dnd_on = dnd_on
        self._icon: Any = None

    def start(self) -> None:
        try:
            import pystray
            from PIL import Image
        except Exception as exc:  # no backend (ValueError) or no display: the backend's own error
            log.info('tray off: %s', exc)
            return
        put = self._put
        menu = pystray.Menu(
            pystray.MenuItem(t('Open Sonare'), lambda: put(DesktopAction('show')), default=True),
            pystray.MenuItem(
                t('Do not disturb'),
                lambda: put(DesktopAction('dnd')),
                checked=lambda _item: self._dnd_on(),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(t('Quit'), lambda: put(DesktopAction('quit'))),
        )
        self._icon = pystray.Icon('sonare', Image.open(ICON), 'Sonare', menu)
        try:
            self._icon.run_detached()
        except Exception as exc:
            log.info('tray off: %s', exc)
            self._icon = None

    @property
    def running(self) -> bool:
        """The icon is in the tray (without a backend `start` does not create it)."""
        return self._icon is not None

    def refresh(self) -> None:
        """Redraws the menu (the Do not disturb check)."""
        if self._icon is not None:
            self._icon.update_menu()

    def stop(self) -> None:
        if self._icon is not None:
            self._icon.stop()
            self._icon = None
