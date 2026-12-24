"""What the shell, Home and History are showing: open dialer, filters, tabs."""

from __future__ import annotations

import json
import webbrowser
from dataclasses import field
from typing import TYPE_CHECKING

from ardor import Field, State, current_page, navigate, toast, window

from sonare import autostart, updates
from sonare.desk import layout
from sonare.desk.layout import DOCK_WIDTH, clamp_dock
from sonare.folder import open_folder
from sonare.i18n import t
from sonare.paths import data_dir
from sonare.runtime import rt
from sonare.telephony.models import UpdateChecked, UpdateFound

if TYPE_CHECKING:
    from ardor import ScrollEvent

    from sonare.telephony.models import Event


def tray_running() -> bool:
    return (tray := rt().tray) is not None and tray.running


HISTORY_ROWS = 60  # each row costs time when the page opens


class DeskState(State):
    dialer: bool = False  # the floating phone is open
    docked: bool = False  # the docked phone in a right column (stored across sessions)
    dock_width: int = DOCK_WIDTH  # docked column width, in px (stored across sessions)
    # narrow window: the page the full-screen phone was opened over; on any other it steps aside
    phone_page: str = ''
    more: bool = False  # the More panel of the bottom menu (narrow window)
    dialer_tab: str = 'keys'  # keys, contacts
    shortcuts: bool = False  # the shortcuts dialog
    about: bool = False  # the About Sonare dialog
    on_top: bool = False  # the window stays on top (stored across sessions)
    start_minimized: bool = False  # the window opens minimized
    close_to_tray: bool = False  # closing hides the window in the tray (stored across sessions)
    check_updates: bool = False  # asks GitHub for a newer version at startup (off by default)
    global_keys: bool = False  # answer, hang up and show from any app (stored across sessions)
    update: UpdateFound | None = None  # the newer release found, shown on Home
    update_state: str = ''  # of a check the user asked for: '', checking, current, failed
    autostart: bool = (
        False  # the app starts with the system (the file or key is the source of truth)
    )
    quality_range: str = '24h'  # 24h, 7d: the Quality card period
    keypad: bool = False  # the DTMF keypad on the call card
    play_ref: str = ''  # the call the WAV being chosen goes to
    text_draft: Field = Field()  # the real-time text being written
    history_filter: str = 'all'  # all, missed, failed, scripts
    history_account: str = 'all'
    history_way: str = 'all'  # all, in, out
    history_range: str = 'all'  # all, today, yesterday, 7, 30, custom
    history_dates: tuple[str, str] = ('', '')  # YYYY-MM-DD, start and end of the custom period
    history_clear: bool = False  # the clear-history dialog
    history_older: str = '30'  # clear what is older than this many days; '0' is everything
    history_search: Field = Field()
    history_rows: int = HISTORY_ROWS  # how many calls the list draws; more come as it scrolls
    accounts_tab: str = 'accounts'  # accounts, keepalive
    account_search: Field = Field()
    contact_search: Field = Field()
    home_cols: layout.Columns = layout.DEFAULT  # the Home cards, per column
    # divider sizes, per page
    panes: layout.Panes = field(default_factory=lambda: layout.load_panes(None))
    home_editing: bool = False  # Customize mode: the layout is a draft until Done

    def boot(self) -> None:
        """Filters start open; the phone comes back docked if it was."""
        self.docked = rt().store.get('dialer_docked') == '1'
        self.dialer = self.docked
        self.dock_width = clamp_dock(rt().store.get('dock_width'))
        self.home_cols = layout.load(rt().store.get('home_layout'))
        if rt().store.get('home_stats') != '1':  # once: a layout saved before these cards existed
            for card in layout.NEW_STATS:
                self.home_cols = layout.add_left(self.home_cols, card)
            rt().store.set('home_layout', layout.dump(self.home_cols))
            rt().store.set('home_stats', '1')
        self.panes = layout.load_panes(rt().store.get('pane_sizes'))
        self.on_top = rt().store.get('on_top') == '1'
        self.start_minimized = rt().store.get('start_minimized') == '1'
        self.close_to_tray = rt().store.get('close_to_tray') == '1'
        self.autostart = autostart.enabled()
        self.check_updates = rt().store.get('check_updates') == '1'
        if self.check_updates:
            updates.check(rt().engine.events.put)
        if rt().store.get('global_keys') == '1':
            self.set_global_keys(True)
        if self.on_top:
            window('on_top')
        if self.start_minimized:
            window('minimize')

    def on_event(self, event: Event) -> None:
        """The shell only reads the root state; the new-version notice is its own."""
        if isinstance(event, UpdateFound):
            self.update = event
        elif isinstance(event, UpdateChecked):
            self.update = event.found or self.update
            self.update_state = 'failed' if event.failed else ('' if event.found else 'current')

    def hides_on_close(self) -> bool:
        """Closing the window only hides it, and only if there is a tray to bring it back."""
        return self.close_to_tray and tray_running()

    def toggle_dialer(self) -> None:
        self.dialer = not self.dialer
        self.phone_page = current_page()

    def phone_here(self) -> bool:
        return self.dialer and self.phone_page == current_page()

    def toggle_phone(self) -> None:
        """The Phone item of the bottom menu."""
        if self.phone_here():
            self.dialer = False
        else:
            self.dialer, self.phone_page = True, current_page()

    def leave_phone(self) -> None:
        """Shows the page behind the full-screen phone; in a wide window nothing changes."""
        self.phone_page = ''

    def open_more(self) -> None:
        self.more = True

    def visit(self, page: str) -> None:
        """A page of the bottom menu: what covers it goes away."""
        self.more = False
        self.leave_phone()
        navigate(page)

    def toggle_dock(self) -> None:
        self.docked = not self.docked
        self.dialer, self.phone_page = True, current_page()
        rt().store.set('dialer_docked', '1' if self.docked else '0')

    def set_dock_width(self, width: int) -> None:
        self.dock_width = width
        rt().store.set('dock_width', str(width))

    def open_dialer(self) -> None:
        """The keypad: opens the phone on the keys tab, where DTMF is sent."""
        self.dialer, self.dialer_tab, self.phone_page = True, 'keys', current_page()

    def close_dialer(self) -> None:
        self.dialer = False

    def ask_clear(self) -> None:
        self.history_clear = True

    def set_clear(self, is_open: bool) -> None:
        self.history_clear = is_open

    def reset_filters(self) -> None:
        self.history_account = self.history_way = self.history_range = 'all'
        self.history_dates = ('', '')

    def history_scrolled(self, event: ScrollEvent) -> None:
        if event.at_top:
            self.history_rows = HISTORY_ROWS
        elif event.at_bottom:
            self.history_rows += HISTORY_ROWS

    def toggle_keypad(self) -> None:
        self.keypad = not self.keypad

    def show_shortcuts(self) -> None:
        self.shortcuts = True

    def set_shortcuts(self, is_open: bool) -> None:
        self.shortcuts = is_open

    def show_about(self) -> None:
        self.about, self.more = True, False

    def open_data(self) -> None:
        open_folder(data_dir())

    def set_about(self, is_open: bool) -> None:
        self.about = is_open

    def toggle_fullscreen(self) -> None:
        window('fullscreen')

    def set_on_top(self, on: bool) -> None:
        self.on_top = on
        rt().store.set('on_top', '1' if on else '0')
        window('on_top' if on else 'off_top')

    def set_start_minimized(self, on: bool) -> None:
        self.start_minimized = on
        rt().store.set('start_minimized', '1' if on else '0')

    def set_check_updates(self, on: bool) -> None:
        self.check_updates = on
        rt().store.set('check_updates', '1' if on else '0')
        if on:
            updates.check(rt().engine.events.put)
        else:
            self.update, self.update_state = None, ''

    def check_now(self) -> None:
        """One check, on demand: the only network use besides the opt-in switch."""
        self.update_state = 'checking'
        updates.check(rt().engine.events.put, asked=True)

    def open_update(self) -> None:
        if self.update is not None:
            webbrowser.open(self.update.url)

    def set_global_keys(self, on: bool) -> None:
        """Turns the global shortcuts on; where the system refuses (Wayland), it stays off."""
        keys = rt().hotkeys
        if keys is None:
            return
        if on and not keys.start():
            toast(
                t('The system refused the shortcuts, or another app uses one of them'),
                tone='warning',
            )
            on = False
        if not on:
            keys.stop()
        self.global_keys = on
        rt().store.set('global_keys', '1' if on else '0')

    def set_close_to_tray(self, on: bool) -> None:
        self.close_to_tray = on
        rt().store.set('close_to_tray', '1' if on else '0')

    def set_autostart(self, on: bool) -> None:
        try:
            autostart.set_enabled(on)
        except OSError as exc:
            toast(
                t('Could not change starting with the system'),
                description=str(exc),
                tone='warning',
            )
            return
        self.autostart = on

    def resize(self, page: str, sizes: list[float]) -> None:
        """A divider was released: stores the page sizes (invalid ones are ignored)."""
        if page in layout.PANES and (fixed := layout.valid_panes(page, sizes)) is not None:
            self.panes = {**self.panes, page: fixed}
            rt().store.set('pane_sizes', json.dumps(self.panes))

    def edit_home(self) -> None:
        self.home_editing = True

    def arrange(self, raw: object) -> None:
        """A card was dropped: the new order applies if it has the same cards as before."""
        cols = layout.load(raw if isinstance(raw, str) else None)
        if cols == layout.DEFAULT and str(raw).replace(' ', '') != layout.dump(cols).replace(
            ' ', ''
        ):
            return  # load returns the default for what it does not understand
        if sorted([*cols[0], *cols[1]]) == sorted([*self.home_cols[0], *self.home_cols[1]]):
            self.home_cols = cols

    def hide_card(self, card: str) -> None:
        self.home_cols = layout.hide(self.home_cols, card)

    def add_card(self, card: str) -> None:
        self.home_cols = layout.add(self.home_cols, card)

    def reset_home(self) -> None:
        self.home_cols = layout.DEFAULT

    def finish_home(self) -> None:
        rt().store.set('home_layout', layout.dump(self.home_cols))
        self.home_editing = False

    def discard_home(self) -> None:
        self.home_cols = layout.load(rt().store.get('home_layout'))
        self.home_editing = False
