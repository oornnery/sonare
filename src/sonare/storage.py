"""Local persistence in SQLite: accounts, call history and preferences.

Passwords never enter here (see `vault.py`).
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, fields
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sonare.i18n import t
from sonare.paths import data_dir  # noqa: F401 (whoever imported from here keeps importing)
from sonare.telephony.models import DIRECT, Account, CallRecord, DialRule, RtpSample, SipMsg

if TYPE_CHECKING:
    from collections.abc import Sequence

_SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY, position INTEGER NOT NULL, data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY, ref TEXT, account_id TEXT, account_label TEXT, incoming INTEGER,
    remote TEXT, started_at REAL, answered_at REAL, ended_at REAL, duration REAL,
    code INTEGER, reason TEXT, call_id TEXT, codec TEXT, mos REAL, answer_time REAL,
    recording TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '', script TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS traces (call INTEGER PRIMARY KEY, sip TEXT NOT NULL, rtp TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS calls_started ON calls (started_at DESC);
"""
_ADD_CALL = """
INSERT INTO calls (
    ref, account_id, account_label, incoming, remote, started_at, answered_at, ended_at,
    duration, code, reason, call_id, codec, mos, answer_time, recording, notes, tags, script,
    pdd, ended_by, end_reason
) VALUES (
    :ref, :account_id, :account_label, :incoming, :remote, :started_at, :answered_at, :ended_at,
    :duration, :code, :reason, :call_id, :codec, :mos, :answer_time, :recording, :notes, :tags,
    :script, :pdd, :ended_by, :end_reason
)
"""
_FIND_CALLS = """
SELECT id, ref, account_id, account_label, incoming, remote, started_at, answered_at, ended_at,
    duration, code, reason, call_id, codec, mos, answer_time, recording, notes, tags, script,
    pdd, ended_by, end_reason
FROM calls
WHERE remote LIKE :like OR call_id LIKE :like OR account_label LIKE :like
    OR notes LIKE :like OR tags LIKE :like
ORDER BY started_at DESC LIMIT :limit
"""
_ADDED = {  # columns that databases of older versions lack
    'recording': "ALTER TABLE calls ADD COLUMN recording TEXT NOT NULL DEFAULT ''",
    'notes': "ALTER TABLE calls ADD COLUMN notes TEXT NOT NULL DEFAULT ''",
    'tags': "ALTER TABLE calls ADD COLUMN tags TEXT NOT NULL DEFAULT ''",
    'script': "ALTER TABLE calls ADD COLUMN script TEXT NOT NULL DEFAULT ''",
    'pdd': 'ALTER TABLE calls ADD COLUMN pdd REAL',
    'ended_by': "ALTER TABLE calls ADD COLUMN ended_by TEXT NOT NULL DEFAULT ''",
    'end_reason': "ALTER TABLE calls ADD COLUMN end_reason TEXT NOT NULL DEFAULT ''",
}
_ACCOUNT_FIELDS = {f.name for f in fields(Account)}
HISTORY_LIMIT = 5000  # calls kept; the oldest drops out when a new one arrives
_TRIM = 'SELECT id, recording FROM calls ORDER BY started_at DESC LIMIT -1 OFFSET ?'


def account_from(data: dict[str, Any]) -> Account:
    """An account from the stored (or imported) JSON: lists become tuples, rules become DialRule."""
    return Account(**{k: _account_value(k, v) for k, v in data.items() if k in _ACCOUNT_FIELDS})


def _rule(data: dict[str, Any]) -> DialRule:
    starts_with = tuple(data.get('starts_with', ()))
    return DialRule(
        **{k: v for k, v in data.items() if k != 'starts_with'}, starts_with=starts_with
    )


def _account_value(key: str, value: Any) -> Any:
    if key == 'headers':
        return tuple(value)
    if key == 'dial_rules':
        return tuple(_rule(rule) for rule in value)
    return value


DIRECT_TEXT = 'Direct (IP or URI)'


class Store:
    def __init__(self, path: Path | str = ':memory:') -> None:
        if isinstance(path, Path):
            path.parent.mkdir(parents=True, exist_ok=True)
        # born on the main thread and used only by Ardor's event thread, one at a time
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(_SCHEMA)
        columns = {row[1] for row in self.db.execute('PRAGMA table_info(calls)')}
        for name, alter in _ADDED.items():
            if name not in columns:
                self.db.execute(alter)

    def close(self) -> None:
        self.db.close()

    # ------------------------------------------------------------ accounts

    def accounts(self) -> tuple[Account, ...]:
        rows = self.db.execute('SELECT data FROM accounts ORDER BY position').fetchall()
        return tuple(account_from(json.loads(data)) for (data,) in rows)

    def save_account(self, account: Account) -> None:
        with self.db:
            self.db.execute(
                'INSERT INTO accounts (id, position, data) VALUES '
                '(?, (SELECT COALESCE(MAX(position), 0) + 1 FROM accounts), ?) '
                'ON CONFLICT (id) DO UPDATE SET data = excluded.data',
                (account.id, json.dumps(asdict(account))),
            )

    def delete_account(self, account_id: str) -> None:
        with self.db:
            self.db.execute('DELETE FROM accounts WHERE id = ?', (account_id,))

    # ------------------------------------------------------------ history

    def add_call(
        self, record: CallRecord, sip: Sequence[SipMsg] = (), rtp: Sequence[RtpSample] = ()
    ) -> int:
        """Saves the call and its trace (signaling and RTP). Returns the row in the history."""
        with self.db:
            row = self.db.execute(_ADD_CALL, asdict(record)).lastrowid or 0
            if sip or rtp:
                self.db.execute(
                    'INSERT INTO traces (call, sip, rtp) VALUES (?, ?, ?)',
                    (
                        row,
                        json.dumps([asdict(m) for m in sip]),
                        json.dumps([asdict(x) for x in rtp]),
                    ),
                )
        return row

    def trim_calls(self, limit: int = HISTORY_LIMIT) -> tuple[str, ...]:
        """Deletes the calls beyond the newest `limit`; returns their recordings."""
        with self.db:
            old = self.db.execute(_TRIM, (limit,)).fetchall()
            for call, _ in old:
                self.db.execute('DELETE FROM calls WHERE id = ?', (call,))
                self.db.execute('DELETE FROM traces WHERE call = ?', (call,))
        return tuple(str(path) for _, path in old if path)

    def recording(self, call_id: int) -> str:
        row = self.db.execute('SELECT recording FROM calls WHERE id = ?', (call_id,)).fetchone()
        return str(row[0]) if row and row[0] else ''

    def recordings(self) -> tuple[str, ...]:
        rows = self.db.execute("SELECT recording FROM calls WHERE recording != ''").fetchall()
        return tuple(str(r[0]) for r in rows)

    def trace(self, call: int) -> tuple[tuple[SipMsg, ...], tuple[RtpSample, ...]]:
        row = self.db.execute('SELECT sip, rtp FROM traces WHERE call = ?', (call,)).fetchone()
        if row is None:
            return (), ()
        return (
            tuple(SipMsg(**m) for m in json.loads(row[0])),
            tuple(RtpSample(**x) for x in json.loads(row[1])),
        )

    def calls(self, search: str = '', limit: int = 500) -> tuple[CallRecord, ...]:
        cursor = self.db.execute(_FIND_CALLS, {'like': f'%{search.strip()}%', 'limit': limit})
        names = [column[0] for column in cursor.description]
        found = []
        for row in cursor:
            values: dict[str, Any] = dict(zip(names, row, strict=True))
            values['incoming'] = bool(values['incoming'])
            if values['account_id'] == DIRECT:  # the stored label is in the language of that time
                values['account_label'] = t(DIRECT_TEXT)
            found.append(CallRecord(**values))
        return tuple(found)

    def delete_call(self, call_id: int) -> None:
        with self.db:
            self.db.execute('DELETE FROM calls WHERE id = ?', (call_id,))
            self.db.execute('DELETE FROM traces WHERE call = ?', (call_id,))

    def set_notes(self, call_id: int, notes: str, tags: str) -> None:
        with self.db:
            self.db.execute(
                'UPDATE calls SET notes = ?, tags = ? WHERE id = ?', (notes, tags, call_id)
            )

    def clear_calls(self, before: float | None = None) -> tuple[str, ...]:
        """Deletes the calls started before `before` (all, without it); returns the recordings."""
        cutoff = float('inf') if before is None else before
        with self.db:
            old = self.db.execute(
                'SELECT recording FROM calls WHERE started_at < ?', (cutoff,)
            ).fetchall()
            self.db.execute(
                'DELETE FROM traces WHERE call IN (SELECT id FROM calls WHERE started_at < ?)',
                (cutoff,),
            )
            self.db.execute('DELETE FROM calls WHERE started_at < ?', (cutoff,))
        return tuple(str(path) for (path,) in old if path)

    # ------------------------------------------------------------ preferences

    def get(self, key: str, default: str = '') -> str:
        row = self.db.execute('SELECT value FROM settings WHERE key = ?', (key,)).fetchone()
        return str(row[0]) if row else default

    def set(self, key: str, value: str) -> None:
        with self.db:
            self.db.execute(
                'INSERT INTO settings (key, value) VALUES (?, ?) '
                'ON CONFLICT (key) DO UPDATE SET value = excluded.value',
                (key, value),
            )
