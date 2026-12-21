"""The "Incoming call" trigger: keeps the arriving calls, by reference, in the engine loop.

The UI sees the call arrive through the `CallChanged` event and starts the run with the reference;
the run (in the same loop) picks up the simple-phone `Call` here. Only runs while some script is
active on that trigger.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import TYPE_CHECKING, Any

from simple_phone import AsyncPhone

if TYPE_CHECKING:
    from collections.abc import Iterable

KEEP = 50  # calls kept at most (old ones drop out)
CALLS: dict[str, Any] = {}  # ref -> Call; only the engine loop touches it


async def watch(engine: Any, accounts: Iterable[str]) -> None:
    """Listens to the open accounts until cancelled."""
    phones = []
    for account in accounts:
        with contextlib.suppress(LookupError):
            phones.append(engine.phone(account))
    await asyncio.gather(*(_listen(p) for p in phones))


async def _listen(phone: Any) -> None:
    async for event in phone.events(AsyncPhone.Incoming):
        if event.call is None:
            continue
        CALLS[event.call.ref] = event.call
        for ref in [r for r, c in CALLS.items() if c.report is not None]:
            CALLS.pop(ref, None)
        while len(CALLS) > KEEP:
            CALLS.pop(next(iter(CALLS)))
