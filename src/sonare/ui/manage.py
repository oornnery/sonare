"""Accounts and Settings: the pages and names the shell uses."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sonare.accounts import views as account_views
from sonare.i18n import t
from sonare.settings import views as settings_views

if TYPE_CHECKING:
    from ardor.components.content import Tone

    from sonare.state import AccountForm, Sonare

STATUS: dict[str, tuple[str, Tone]] = {
    'off': (t('Off', ctx='fem'), 'secondary'),
    'connecting': (t('Registering'), 'warning'),
    'registered': (t('Registered'), 'success'),
    'ready': (t('Not registered'), 'info'),
    'failed': (t('Failed'), 'destructive'),
}
ENGINE: dict[str, tuple[str, Tone]] = {
    'starting': (t('Starting'), 'warning'),
    'running': (t('Engine active'), 'success'),
    'failed': (t('Engine stopped'), 'destructive'),
}


def accounts(s: Sonare):
    """The account list, or the editor when an account is open (`Sonare.form.open`)."""
    yield from account_views.page(s)


def settings(s: Sonare):
    yield from settings_views.page(s)


def account_dialog(f: AccountForm):
    """The editor became a page: there is no dialog anymore. Stays so the shell does not break."""
    yield from ()
