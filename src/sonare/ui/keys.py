"""Keyboard shortcuts: one table feeds the app keys, the Shortcuts dialog and the menus.

Whoever adds a shortcut puts one line in `KEYS`; the list the user sees cannot diverge.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ardor import current_page, focus, toast

from sonare.desk.state import DeskState
from sonare.i18n import t
from sonare.state import Sonare

if TYPE_CHECKING:
    from collections.abc import Callable

# each page's search field (Ctrl+F); with no row here, the page has no search
SEARCH = {
    'home': 'contact-search',
    'history': 'search',
    'contacts': 'contact-search',
    'accounts': 'account-search',
    'automation': 'scr-search',
    'logs': 'log-search',
    'tools': 'codes-search',
    'settings': 'var-search',
}
OUTGOING_SLOTS = range(1, 10)


@dataclass(frozen=True)
class Key:
    group: str
    shown: str  # how the user reads the key
    text: str
    handlers: dict[str, Callable[..., Any]] = field(
        default_factory=dict
    )  # key → handler; empty: the browser's


def outgoing_nth(n: int):
    """Ctrl+N picks the Nth account in the list as the outgoing one."""

    def choose(s: Sonare) -> None:
        if n > len(s.accounts):
            return
        account = s.accounts[n - 1].account
        if not account.enabled:
            toast(t('{label} is turned off', label=account.label), tone='warning')
            return
        s.choose_outgoing(account.id)
        toast(t('Outgoing through {label}', label=account.label))

    return choose


def zoom_by(step: int):
    def zoom(s: Sonare) -> None:
        s.zoom(step)

    return zoom


def focus_search(s: Sonare) -> None:
    """Ctrl+F: focus goes to the page search, if it has one."""
    if (key := SEARCH.get(current_page())) is not None:
        focus(key)


def one(group: str, shown: str, text: str, handler: Callable[..., Any] | None = None) -> Key:
    return Key(group, shown, text, {shown.lower(): handler} if handler else {})


GENERAL, CALL, CHAT = t('General'), t('Call'), t('Messages')
GLOBAL = t('From any app (turned on in Settings)')
KEYS = {
    'palette': one(GENERAL, 'Ctrl+K', t('Search or call')),
    'sidebar': one(GENERAL, 'Ctrl+B', t('Collapse the sidebar'), Sonare.toggle_sidebar),
    'shortcuts': one(GENERAL, 'Ctrl+/', t('Show the shortcuts'), DeskState.show_shortcuts),
    'search': one(GENERAL, 'Ctrl+F', t('Search this page'), focus_search),
    'contact': one(GENERAL, 'Ctrl+N', t('New contact'), Sonare.new_contact),
    'zoom_in': one(GENERAL, 'Ctrl+=', t('Zoom in'), zoom_by(1)),
    'zoom_out': one(GENERAL, 'Ctrl+-', t('Zoom out'), zoom_by(-1)),
    'zoom_reset': one(GENERAL, 'Ctrl+0', t('Actual size'), zoom_by(0)),
    'fullscreen': one(GENERAL, 'F11', t('Full screen'), DeskState.toggle_fullscreen),
    'escape': one(GENERAL, 'Esc', t('Close the window or the search')),
    'quit': one(GENERAL, 'Ctrl+Q', t('Quit'), Sonare.quit),
    'phone': one(CALL, 'Ctrl+D', t('Open the phone'), DeskState.toggle_dialer),
    'redial': one(CALL, 'Ctrl+R', t('Redial the last call'), Sonare.redial),
    'redial_alt': one(CALL, 'Ctrl+Shift+R', t('Redial the last call'), Sonare.redial),
    'account': Key(
        CALL,
        'Ctrl+1…9',
        t('Choose the outgoing account'),
        {f'ctrl+{n}': outgoing_nth(n) for n in OUTGOING_SLOTS},
    ),
    'dial': one(CALL, 'Enter', t('Call the typed number')),
    'answer': one(CALL, 'Ctrl+Enter', t('Answer the ringing call'), Sonare.answer_ringing),
    'hangup': one(CALL, 'Ctrl+E', t('Hang up'), Sonare.hangup_live),
    'mute': one(CALL, 'Ctrl+M', t('Mute'), Sonare.mute_active),
    'hold': one(CALL, 'Ctrl+H', t('Hold'), Sonare.hold_active),
    'transfer': one(CALL, 'Ctrl+T', t('Transfer'), Sonare.transfer_active),
    'send': one(CHAT, 'Enter', t('Send the message')),
    'global_answer': one(GLOBAL, 'Ctrl+Alt+A', t('Answer the ringing call')),
    'global_hangup': one(GLOBAL, 'Ctrl+Alt+H', t('Hang up')),
    'global_show': one(GLOBAL, 'Ctrl+Alt+S', t('Show the window')),
}
REGISTERED = {combo: handler for key in KEYS.values() for combo, handler in key.handlers.items()}


def shortcuts() -> dict[str, list[tuple[str, str]]]:
    """The rows of the Shortcuts dialog, by group, in table order."""
    groups: dict[str, list[tuple[str, str]]] = {}
    for key in KEYS.values():
        groups.setdefault(key.group, []).append((key.shown, key.text))
    return groups


def hint(name: str) -> str:
    """A command's key for the menus."""
    return KEYS[name].shown
