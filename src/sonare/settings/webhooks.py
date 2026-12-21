"""Webhooks: a POST with JSON for each checked event, signed with HMAC-SHA256 when there is a
secret.

Only goes to the URLs the user registered, http and https only, on a thread outside the UI. A
failure becomes a line in Logs, never an exception.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from sonare.i18n import t
from sonare.settings.variables import expand

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from sonare.storage import Store

EVENTS = {
    'call.incoming': t('Incoming call'),
    'call.answered': t('Call answered'),
    'call.ended': t('Call ended'),
    'call.low_mos': t('Low quality (MOS)'),
    'account.failed': t('Account down'),
    'trunk.down': t('Server stopped responding'),
    'trunk.up': t('Server is back'),
    'message.received': t('Message received'),
    'test.finished': t('Test finished'),
    'test.failed': t('Test failed'),
}
TIMEOUT_S = 5
SAMPLE = {
    'event': 'call.ended',
    'at': 1797360000.0,
    'data': {
        'account': 'lab',
        'direction': 'out',
        'remote': '1002',
        'code': 200,
        'reason': 'OK',
        'call_id': 'a84b4c76e66710',
        'mos': 4.31,
        'connected': 42.5,
    },
}
_SCHEMA = 'CREATE TABLE IF NOT EXISTS webhooks (id TEXT PRIMARY KEY, position INTEGER, data TEXT)'


@dataclass(frozen=True)
class Webhook:
    id: str
    url: str = ''
    events: tuple[str, ...] = ('call.ended',)
    enabled: bool = True
    secret: str = ''  # only `${variable}`: the value stays in the vault, never here


def check_url(url: str) -> str:
    url = url.strip()
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or parts.hostname is None or not parts.hostname:
        raise ValueError(t('Invalid URL: use http:// or https://'))
    return url


def check_secret(secret: str) -> str:
    secret = secret.strip()
    if secret and not (secret.startswith('${') and secret.endswith('}')):
        raise ValueError(t('The secret is a secret-type variable, such as ${webhook_secret}'))
    return secret


def load(store: Store) -> tuple[Webhook, ...]:
    store.db.execute(_SCHEMA)
    rows = store.db.execute('SELECT data FROM webhooks ORDER BY position').fetchall()
    found = []
    for (data,) in rows:
        values = json.loads(data)
        values['events'] = tuple(e for e in values.get('events', ()) if e in EVENTS)
        found.append(Webhook(**values))
    return tuple(found)


def save_all(store: Store, hooks: tuple[Webhook, ...]) -> None:
    with store.db:
        store.db.execute(_SCHEMA)
        store.db.execute('DELETE FROM webhooks')
        for position, hook in enumerate(hooks):
            store.db.execute(
                'INSERT INTO webhooks (id, position, data) VALUES (?, ?, ?)',
                (hook.id, position, json.dumps(asdict(hook))),
            )


def sign(body: bytes, secret: str) -> str:
    return 'sha256=' + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def request(hook: Webhook, event: str, data: Mapping[str, Any], values: Mapping[str, str]):
    """The ready request, not yet sent. Raises `ValueError` on an invalid URL or secret."""
    body = json.dumps(
        {'event': event, 'at': time.time(), 'data': dict(data)}, ensure_ascii=False
    ).encode()
    headers = {
        'Content-Type': 'application/json',
        'User-Agent': 'sonare-webhook',
        'X-Sonare-Event': event,
    }
    if hook.secret:
        headers['X-Sonare-Signature'] = sign(body, expand(hook.secret, values))
    url = check_url(hook.url)  # http and https only
    return urllib.request.Request(url, data=body, headers=headers, method='POST')  # noqa: S310


def post(
    hook: Webhook, event: str, data: Mapping[str, Any], values, report: Callable[[bool, str], None]
) -> None:
    """Sends on a thread. `report(ok, text)` runs on it, with the result."""

    def run() -> None:
        try:
            req = request(hook, event, data, values)
            # the URL went through check_url: http and https only, never file:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as answer:  # noqa: S310  # nosec B310
                report(True, f'{answer.status} {answer.reason}')
        except urllib.error.HTTPError as exc:
            report(False, f'{exc.code} {exc.reason}')
        except (OSError, ValueError) as exc:
            report(False, str(exc))

    threading.Thread(target=run, name='sonare-webhook', daemon=True).start()
