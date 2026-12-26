"""Keyboard, palette and menu commands. `Sonare` inherits from here.

Call commands act on the active call (the answered one, else the ringing one, else the latest)
and do nothing without a call. A plain class: Ardor runs inherited methods at the root.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from ardor import confirm, navigate, prompt, quit_app, toast
from ardor.theme import SCALES

from sonare import paths
from sonare.i18n import t
from sonare.runtime import rt

if TYPE_CHECKING:
    from sonare.automation.state import AutomationState
    from sonare.contacts.state import ContactsState
    from sonare.desk.state import DeskState
    from sonare.settings.state import SettingsState
    from sonare.telephony.models import CallInfo


class CommandsMixin:
    if TYPE_CHECKING:
        calls: tuple[CallInfo, ...]
        prefs: SettingsState
        contacts: ContactsState
        automation: AutomationState
        desk: DeskState

        def answer(self, ref: str) -> None: ...
        def toggle_hold(self, ref: str) -> None: ...
        def toggle_mute(self, ref: str) -> None: ...
        def ask_transfer(self, ref: str) -> None: ...
        def _dial(self, text: str) -> None: ...

    def ask_profile(self) -> None:
        prompt(
            t('Letters, digits, dot, dash or underscore. Each profile keeps its own accounts, '
              'settings and history.'),
            type(self).switch_profile,
            title=t('New profile'),
            placeholder=t('work'),
            ok=t('Create and switch'),
            cancel=t('Cancel'),
        )  # fmt: skip

    def switch_profile(self, name: str) -> None:
        """Closes Sonare and opens it again on `name`, created if it does not exist."""
        name = name.strip()
        if name == paths.active_profile():
            return
        if self.calls:
            toast(t('Hang up before changing the profile'), tone='warning')
            return
        try:
            paths.use_profile(name)
        except ValueError, OSError:
            toast(t('This name cannot be a profile'), tone='destructive')
            return
        rt().relaunch = True
        quit_app()

    def ringing_call(self) -> CallInfo | None:
        return next((c for c in self.calls if c.ringing), None)

    def active_call(self) -> CallInfo | None:
        """The answered call, else the ringing one, else the latest."""
        answered = next((c for c in self.calls if c.answered_at is not None), None)
        return answered or self.ringing_call() or (self.calls[-1] if self.calls else None)

    def answer_ringing(self) -> None:
        if (call := self.ringing_call()) is not None:
            self.answer(call.ref)

    def mute_active(self) -> None:
        if (call := self.active_call()) is not None:
            self.toggle_mute(call.ref)

    def hold_active(self) -> None:
        if (call := self.active_call()) is not None:
            self.toggle_hold(call.ref)

    def transfer_active(self) -> None:
        if (call := self.active_call()) is not None:
            self.ask_transfer(call.ref)

    def dial_typed(self, text: str) -> None:
        """The palette's "Call <text>" and the call buttons of a contact or an ended call: same
        path as the dialer."""
        self._dial(text)

    # ------------------------------------------------------------ screens

    def new_contact(self) -> None:
        navigate('contacts')
        self.contacts.new()

    def import_contacts(self) -> None:
        navigate('contacts')
        self.contacts.ask_import()

    def new_script(self) -> None:
        navigate('automation')
        self.automation.open_new()

    def open_settings(self, section: str) -> None:
        self.prefs.go(section)
        navigate('settings')

    # ------------------------------------------------------------ zoom and engine

    def zoom(self, step: int) -> None:
        """Zoom in or out: steps through the Appearance panel scales; 0 resets to 100%."""
        look = self.prefs.look
        stops = sorted({*SCALES, look.scale})
        scale = (
            100 if step == 0 else stops[max(0, min(len(stops) - 1, stops.index(look.scale) + step))]
        )
        if scale != look.scale:
            self.prefs.restyle(replace(look, scale=scale))
        toast(t('Zoom {scale}%', scale=scale))

    def reconnect(self) -> None:
        """Restart the engine with the same preferences: accounts reopen and register again."""
        if not self.calls:
            self.restart()
            return
        confirm(
            t('{n} calls in progress will be hung up.', n=len(self.calls)),
            CommandsMixin.restart,
            title=t('Reconnect the accounts?'),
            yes=t('Reconnect'),
            no=t('Cancel'),
            destructive=True,
        )

    def restart(self) -> None:
        self.prefs.restart_engine()
        rt().journal.log('info', 'engine', 'Reconnect requested by the user')
        toast(t('Reconnecting the accounts…'))
