"""The new-version notice: asks GitHub for the latest release, only when the user turned it on."""

from __future__ import annotations

import json
import re
import threading
import urllib.request
from typing import TYPE_CHECKING

from sonare import __version__
from sonare.telephony.models import UpdateFound

if TYPE_CHECKING:
    from collections.abc import Callable

REPO = 'https://github.com/oornnery/sonare'
LATEST = 'https://api.github.com/repos/oornnery/sonare/releases/latest'
TIMEOUT_S = 8
ANSWER_LIMIT = 1 << 20  # bytes read from the answer
_TAG = re.compile(r'v(\d+)\.(\d+)\.(\d+)')


def newer(tag: str, current: str = __version__) -> bool:
    """`v0.0.13` against `0.0.12`. A tag in another form is never newer."""
    found, mine = _TAG.fullmatch(tag), _TAG.fullmatch(f'v{current}')
    if found is None or mine is None:
        return False
    return tuple(map(int, found.groups())) > tuple(map(int, mine.groups()))


def latest(url: str = LATEST) -> UpdateFound | None:
    """The newer release, or None: none, no network, or an answer that is not a release."""
    request = urllib.request.Request(url, headers={'Accept': 'application/vnd.github+json'})  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as answer:  # noqa: S310  # nosec B310
            data = json.loads(answer.read(ANSWER_LIMIT))
    except OSError, ValueError:
        return None
    tag = data.get('tag_name') if isinstance(data, dict) else None
    if not isinstance(tag, str) or not newer(tag):
        return None
    return UpdateFound(tag[1:], f'{REPO}/releases/tag/{tag}')  # the page is built here, not read


def check(put: Callable[[UpdateFound], object]) -> None:
    """Looks in the background and hands the newer release, if any, to `put`."""

    def run() -> None:
        if (found := latest()) is not None:
            put(found)

    threading.Thread(target=run, name='sonare-updates', daemon=True).start()
