"""System tray and notifications.

Each runs on its own thread and talks to the app only through the engine event queue
(`DesktopAction`), like everything else that comes from outside: nothing here touches the UI state.
Without a notification or tray server (a Linux without D-Bus, a test), it turns off quietly
and notes it in the log once.
"""

from __future__ import annotations

import asyncio
import logging
import sys
import threading
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Callable

log = logging.getLogger(__name__)
ICON_SIZE = 64
BARS = (0.35, 0.7, 1.0, 0.55, 0.3)  # the waveform of the app icon


@dataclass(frozen=True)
class DesktopAction:
    """A request from the tray, a notification or a global shortcut."""

    name: Literal['show', 'answer', 'hangup', 'reject', 'dnd', 'quit']
    ref: str = ''


class Notifier:
    """Incoming call notification, with Answer and Reject."""

    def __init__(self, put: Callable[[Any], object]) -> None:
        self._put = put
        self._ids: dict[str, str] = {}  # call ref -> notification id
        self._loop: asyncio.AbstractEventLoop | None = None
        self._notifier: Any = None

    def start(self) -> None:
        try:
            from desktop_notifier import DesktopNotifier
        except ImportError as exc:
            log.info('notifications off: %s', exc)
            return
        self._notifier = DesktopNotifier(app_name='Sonare')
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
            self._loop.call_soon_threadsafe(self._loop.stop)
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
        except Exception as exc:  # no backend (ValueError) or no display: the backend's own error
            log.info('tray off: %s', exc)
            return
        if sys.platform == 'linux' and not pystray.Icon.__module__.endswith('_appindicator'):
            # The GTK backend runs a second GLib loop next to the window one (GLib warnings and
            # freezes) and X11 finds no tray on Wayland: on Linux, AppIndicator only.
            log.info('tray off: AppIndicator missing (libayatana-appindicator)')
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
        self._icon = pystray.Icon('sonare', icon_image(), 'Sonare', menu)
        try:
            self._icon.run_detached()
        except Exception as exc:
            log.info('tray off: %s', exc)
            self._icon = None
            return
        notifier = getattr(self._icon, '_notifier', None)
        if notifier is not None:
            # pystray closes, at exit, a notification of its own that Sonare never shows, and
            # D-Bus answers "not found": a traceback on every quit
            notifier.hide = lambda: None

    @property
    def running(self) -> bool:
        """The icon is in the tray (without a backend or without AppIndicator, `start` does not
        create it)."""
        return self._icon is not None

    def refresh(self) -> None:
        """Redraws the menu (the Do not disturb check)."""
        if self._icon is not None:
            self._icon.update_menu()

    def stop(self) -> None:
        if self._icon is not None:
            self._icon.stop()
            self._icon = None


def icon_image() -> Any:
    """The app icon drawn on the spot: a square with the waveform."""
    from PIL import Image, ImageDraw

    size = ICON_SIZE
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=size // 5, fill=(24, 24, 27, 255))
    step = size // (len(BARS) + 2)
    for i, height in enumerate(BARS):
        x = step * (i + 1) + step // 4
        half = int(size * 0.32 * height)
        draw.rounded_rectangle(
            (x, size // 2 - half, x + step // 2, size // 2 + half), radius=2, fill='white'
        )
    return image
