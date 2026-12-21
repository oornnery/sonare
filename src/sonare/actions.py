"""Actions any part of the app can request, without knowing the root state."""

from __future__ import annotations

from sonare.i18n import t
from sonare.runtime import rt
from sonare.telephony import dialplan
from sonare.telephony.models import DIRECT


def outgoing_account() -> str:
    """The account chosen to originate calls (or the direct account)."""
    services = rt()
    saved = services.store.get('outgoing', DIRECT)
    enabled = {a.id for a in services.store.accounts() if a.enabled}
    return saved if saved in enabled else DIRECT


def dial(text: str, account_id: str | None = None) -> str:
    """Dials `text` through the given account (or the chosen one). Returns the dialed destination.

    Raises `ValueError`, with the message for the user, when the destination is unusable.
    """
    target = dialplan.normalize(text)
    account_id = account_id or outgoing_account()
    if account_id == DIRECT and not dialplan.has_host(target):
        raise ValueError(t('With no account chosen, the destination needs a host: 1002@10.0.0.5'))
    rt().engine.dial(account_id, target)
    return target
