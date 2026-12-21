"""Contacts and messages in the app SQLite (`rt().store.db`).

Literal SQL, always with parameters.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from sonare.i18n import t

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterable

_SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, numbers TEXT NOT NULL, company TEXT NOT NULL,
    email TEXT NOT NULL, notes TEXT NOT NULL, tags TEXT NOT NULL, favorite INTEGER NOT NULL,
    account TEXT NOT NULL, watch INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, peer TEXT NOT NULL, account_id TEXT NOT NULL,
    outgoing INTEGER NOT NULL, body TEXT NOT NULL, at REAL NOT NULL, status TEXT NOT NULL,
    code INTEGER, reason TEXT NOT NULL DEFAULT '', key TEXT NOT NULL DEFAULT '',
    unread INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS messages_peer ON messages (peer, at);
CREATE INDEX IF NOT EXISTS messages_key ON messages (key);
"""
_CONTACT_COLUMNS = (
    'SELECT id, name, numbers, company, email, notes, tags, favorite, account, watch, labels, blf '
    'FROM contacts'
)
_INSERT_CONTACT = (
    'INSERT INTO contacts (name, numbers, company, email, notes, tags, favorite, account, watch, '
    'labels, blf) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)'
)
MAX_PER_PEER = 500  # messages kept per peer; the oldest drop out
MAX_STORED = 20_000  # in total: a host flooding the SIP port does not fill the disk
MAX_PEER = 256  # characters of the sender's address
_MESSAGE_COLUMNS = (
    'SELECT id, peer, account_id, outgoing, body, at, status, code, reason, key FROM messages'
)
_CONVERSATIONS = """
SELECT m.peer, m.account_id, m.body, m.at, m.outgoing,
    (SELECT COUNT(*) FROM messages u WHERE u.peer = m.peer AND u.unread = 1)
FROM messages m
WHERE m.id = (
    SELECT x.id FROM messages x WHERE x.peer = m.peer ORDER BY x.at DESC, x.id DESC LIMIT 1
)
ORDER BY m.at DESC
"""
_DIGITS_PUNCTUATION = re.compile(r'[\s().\-]')
_DIALABLE = re.compile(r'\+?[0-9*#]+')


@dataclass(frozen=True)
class Contact:
    id: int
    name: str
    numbers: tuple[str, ...]
    company: str = ''
    email: str = ''
    notes: str = ''
    tags: tuple[str, ...] = ()
    favorite: bool = False
    account: str = ''  # preferred account; empty: the one chosen on the phone
    watch: bool = False  # monitor the presence of the first number
    labels: tuple[str, ...] = ()  # each number's label, in the same order ('' without a label)
    blf: bool = False  # monitor the line state (BLF) of the first number

    def label(self, index: int) -> str:
        return (self.labels[index] if index < len(self.labels) else '') or t('number')


@dataclass(frozen=True)
class Message:
    id: int
    peer: str
    account_id: str
    outgoing: bool
    body: str
    at: float
    status: str  # sending, delivered, failed, received
    code: int | None = None
    reason: str = ''
    key: str = ''


@dataclass(frozen=True)
class Conversation:
    peer: str
    account_id: str
    last: str
    at: float
    outgoing: bool
    unread: int


def create(db: sqlite3.Connection) -> None:
    db.executescript(_SCHEMA)
    columns = {row[1] for row in db.execute('PRAGMA table_info(contacts)')}
    with db:  # databases from before labels and BLF
        if 'labels' not in columns:
            db.execute("ALTER TABLE contacts ADD COLUMN labels TEXT NOT NULL DEFAULT '[]'")
        if 'blf' not in columns:
            db.execute('ALTER TABLE contacts ADD COLUMN blf INTEGER NOT NULL DEFAULT 0')


# ---------------------------------------------------------------- addresses


def number_key(text: str) -> str:
    """The number or URI in comparable form.

    `"Ana" <sip:11 4002-8922@PBX>;tag=1` becomes `1140028922@pbx`.
    """
    inner = text.strip().rsplit('<', 1)[-1].split('>', 1)[0].strip().lower()
    for scheme in ('sips:', 'sip:', 'tel:'):
        inner = inner.removeprefix(scheme)
    user, at, host = inner.split(';', 1)[0].partition('@')
    digits = _DIGITS_PUNCTUATION.sub('', user)
    if _DIALABLE.fullmatch(digits):
        user = digits
    return f'{user}{at}{host}'


def peer_key(text: str, domain: str = '') -> str:
    """Like `number_key`, with the account domain when the host is missing: `1002` becomes
    `1002@pbx`."""
    key = number_key(text)
    if key and '@' not in key and domain:
        return f'{key}@{domain.lower()}'
    return key


# ---------------------------------------------------------------- contacts


def _contact(row: tuple[Any, ...]) -> Contact:
    cid, name, numbers, company, email, notes, tags, favorite, account, watch, labels, blf = row
    return Contact(
        cid, name, tuple(json.loads(numbers)), company, email, notes, tuple(json.loads(tags)),
        bool(favorite), account, bool(watch), tuple(json.loads(labels)), bool(blf),
    )  # fmt: skip


def contacts(db: sqlite3.Connection) -> tuple[Contact, ...]:
    rows = db.execute(_CONTACT_COLUMNS + ' ORDER BY name COLLATE NOCASE, id').fetchall()
    return tuple(_contact(row) for row in rows)


def _values(c: Contact) -> tuple[Any, ...]:
    return (
        c.name, json.dumps(c.numbers), c.company, c.email, c.notes, json.dumps(c.tags),
        int(c.favorite), c.account, int(c.watch), json.dumps(c.labels), int(c.blf),
    )  # fmt: skip


def save_contact(db: sqlite3.Connection, c: Contact) -> int:
    """Saves the contact (new when `id` is 0). Returns the id."""
    with db:
        if c.id:
            db.execute(
                'UPDATE contacts SET name = ?, numbers = ?, company = ?, email = ?, notes = ?, '
                'tags = ?, favorite = ?, account = ?, watch = ?, labels = ?, blf = ? WHERE id = ?',
                (*_values(c), c.id),
            )
            return c.id
        cursor = db.execute(_INSERT_CONTACT, _values(c))
        return cursor.lastrowid or 0


def add_contacts(db: sqlite3.Connection, found: Iterable[Contact]) -> None:
    """Several new contacts in a single transaction (import)."""
    with db:
        db.executemany(_INSERT_CONTACT, [_values(c) for c in found])


def delete_contact(db: sqlite3.Connection, contact_id: int) -> None:
    with db:
        db.execute('DELETE FROM contacts WHERE id = ?', (contact_id,))


def contact_of_peer(peer: str, known: Iterable[Contact]) -> Contact | None:
    """A peer's contact; a number without a host matches any host."""
    user = peer.split('@', 1)[0]
    for c in known:
        keys = {number_key(n) for n in c.numbers}
        if peer in keys or user in keys:
            return c
    return None


def name_of(peer: str, known: Iterable[Contact]) -> str:
    c = contact_of_peer(peer, known)
    return c.name if c else ''


def owner_of(numbers: Iterable[str], known: Iterable[Contact], skip: int = 0) -> Contact | None:
    """The contact (except `skip`) that already has one of these numbers, compared in normalized
    form."""
    wanted = {number_key(n) for n in numbers}
    return next(
        (c for c in known if c.id != skip and wanted & {number_key(n) for n in c.numbers}), None
    )


# ---------------------------------------------------------------- messages


def _message(row: tuple[Any, ...]) -> Message:
    mid, peer, account_id, outgoing, body, at, status, code, reason, key = row
    return Message(mid, peer, account_id, bool(outgoing), body, at, status, code, reason, key)


def add_message(db: sqlite3.Connection, m: Message, *, unread: bool = False) -> int:
    """Saves the message and deletes the oldest beyond the peer's cap and the total."""
    with db:
        cursor = db.execute(
            'INSERT INTO messages (peer, account_id, outgoing, body, at, status, code, reason, '
            'key, unread) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                m.peer, m.account_id, int(m.outgoing), m.body, m.at, m.status, m.code, m.reason,
                m.key, int(unread),
            ),
        )  # fmt: skip
        db.execute(
            'DELETE FROM messages WHERE peer = ? AND id NOT IN '
            '(SELECT id FROM messages WHERE peer = ? ORDER BY at DESC, id DESC LIMIT ?)',
            (m.peer, m.peer, MAX_PER_PEER),
        )
        db.execute(
            'DELETE FROM messages WHERE id NOT IN '
            '(SELECT id FROM messages ORDER BY at DESC, id DESC LIMIT ?)',
            (MAX_STORED,),
        )
        return cursor.lastrowid or 0


def thread(db: sqlite3.Connection, peer: str) -> tuple[Message, ...]:
    rows = db.execute(_MESSAGE_COLUMNS + ' WHERE peer = ? ORDER BY at, id', (peer,)).fetchall()
    return tuple(_message(row) for row in rows)


def settle(db: sqlite3.Connection, key: str, status: str, code: int | None, reason: str) -> str:
    """Saves the send result of message `key`. Returns the peer ('' if not from here)."""
    row = db.execute('SELECT peer FROM messages WHERE key = ? AND outgoing = 1', (key,)).fetchone()
    if row is None:
        return ''
    with db:
        db.execute(
            'UPDATE messages SET status = ?, code = ?, reason = ? WHERE key = ?',
            (status, code, reason, key),
        )
    return str(row[0])


def fail_latest(db: sqlite3.Connection, reason: str) -> str:
    """Marks the last still-sending message as failed. Returns the peer ('' if none)."""
    row = db.execute(
        "SELECT key, peer FROM messages WHERE status = 'sending' ORDER BY at DESC, id DESC LIMIT 1"
    ).fetchone()
    return settle(db, row[0], 'failed', None, reason) if row else ''


def fail_pending(db: sqlite3.Connection, reason: str) -> None:
    """Those left sending when Sonare closed: the result will never arrive."""
    with db:
        db.execute(
            "UPDATE messages SET status = 'failed', reason = ? WHERE status = 'sending'", (reason,)
        )


def conversations(db: sqlite3.Connection) -> tuple[Conversation, ...]:
    rows = db.execute(_CONVERSATIONS).fetchall()
    return tuple(Conversation(p, a, b, at, bool(o), n) for p, a, b, at, o, n in rows)


def mark_read(db: sqlite3.Connection, peer: str) -> None:
    with db:
        db.execute('UPDATE messages SET unread = 0 WHERE peer = ? AND unread = 1', (peer,))


def delete_message(db: sqlite3.Connection, message_id: int) -> None:
    with db:
        db.execute('DELETE FROM messages WHERE id = ?', (message_id,))


def delete_conversation(db: sqlite3.Connection, peer: str) -> None:
    with db:
        db.execute('DELETE FROM messages WHERE peer = ?', (peer,))
