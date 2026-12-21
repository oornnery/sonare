"""The script tables: scripts, runs and allowed destinations."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass, replace
from typing import TYPE_CHECKING, Any

from sonare.automation.check import dump, from_data
from sonare.automation.summary import CallRow

if TYPE_CHECKING:
    import sqlite3

    from sonare.automation.model import Script

log = logging.getLogger(__name__)
SCHEMA = """
CREATE TABLE IF NOT EXISTS automation_scripts (
    id TEXT PRIMARY KEY, data TEXT NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS automation_runs (
    id INTEGER PRIMARY KEY, scenario_id TEXT NOT NULL, name TEXT NOT NULL, started_at REAL NOT NULL,
    duration REAL NOT NULL, ok INTEGER NOT NULL, reason TEXT NOT NULL, report TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS automation_runs_started ON automation_runs (started_at DESC);
CREATE TABLE IF NOT EXISTS automation_destinations (pattern TEXT PRIMARY KEY);
"""
RUNS_SHOWN = 200


@dataclass(frozen=True)
class StepView:
    index: int  # in the script (disabled ones count too)
    label: str
    status: str = 'pending'  # pending, running, passed, failed, skipped
    detail: str = ''
    seconds: float | None = None
    iteration: int = 0


@dataclass(frozen=True)
class RunRecord:
    scenario_id: str  # the script
    name: str
    started_at: float
    duration: float | None = None
    ok: bool | None = None  # None: running
    reason: str = ''
    steps: tuple[StepView, ...] = ()
    log: tuple[str, ...] = ()
    calls: tuple[CallRow, ...] = ()
    trigger: str = 'manual'
    id: int = 0

    @property
    def status(self) -> str:
        return 'running' if self.ok is None else 'passed' if self.ok else 'failed'


def create(db: sqlite3.Connection) -> None:
    db.executescript(SCHEMA)


def scripts(db: sqlite3.Connection) -> tuple[Script, ...]:
    found = []
    rows = db.execute('SELECT id, data FROM automation_scripts')
    for script_id, data in rows:
        try:
            found.append(_from_json(script_id, json.loads(data)))
        except (ValueError, KeyError, TypeError) as exc:
            log.warning('script %s ignorado: %s', script_id, exc)
    return tuple(sorted(found, key=lambda s: s.name.lower()))


def _from_json(script_id: str, data: dict[str, Any]) -> Script:
    script = from_data(data)
    ids = data.get('ids', [])
    steps = tuple(
        replace(s, id=ids[i]) if i < len(ids) and isinstance(ids[i], str) else s
        for i, s in enumerate(script.steps)
    )
    return replace(
        script,
        steps=steps,
        id=script_id,
        active=data.get('active') is True,
        pinned=data.get('pinned') is True,
    )


def save(db: sqlite3.Connection, script: Script) -> None:
    data = json.loads(dump(script))
    data.update(active=script.active, pinned=script.pinned, ids=[s.id for s in script.steps])
    with db:
        db.execute(
            'INSERT OR REPLACE INTO automation_scripts (id, data, updated_at) VALUES (?, ?, ?)',
            (script.id, json.dumps(data, ensure_ascii=False), time.time()),
        )


def delete(db: sqlite3.Connection, script_id: str) -> None:
    with db:
        db.execute('DELETE FROM automation_scripts WHERE id = ?', (script_id,))


def add_run(db: sqlite3.Connection, run: RunRecord) -> int:
    report = json.dumps(
        {
            'steps': [asdict(s) for s in run.steps],
            'log': list(run.log),
            'calls': [asdict(c) for c in run.calls],
            'trigger': run.trigger,
        },
        ensure_ascii=False,
    )
    with db:
        cursor = db.execute(
            'INSERT INTO automation_runs'
            ' (scenario_id, name, started_at, duration, ok, reason, report)'
            ' VALUES (?, ?, ?, ?, ?, ?, ?)',
            (
                run.scenario_id,
                run.name,
                run.started_at,
                run.duration or 0.0,
                bool(run.ok),
                run.reason,
                report,
            ),
        )
    return cursor.lastrowid or 0


def runs(db: sqlite3.Connection) -> tuple[RunRecord, ...]:
    rows = db.execute(
        'SELECT id, scenario_id, name, started_at, duration, ok, reason, report'
        ' FROM automation_runs ORDER BY started_at DESC LIMIT ?',
        (RUNS_SHOWN,),
    )
    found = []
    for run_id, script_id, name, started, duration, ok, reason, report in rows:
        data = json.loads(report)
        steps = tuple(StepView(**s) for s in data['steps'])
        calls = tuple(CallRow(**c) for c in data.get('calls', []))
        found.append(
            RunRecord(
                script_id,
                name,
                started,
                duration,
                bool(ok),
                reason,
                steps,
                tuple(data['log']),
                calls,
                data.get('trigger', 'manual'),
                run_id,
            )
        )
    return tuple(found)


def last_started(db: sqlite3.Connection, script_id: str) -> float | None:
    row = db.execute(
        'SELECT MAX(started_at) FROM automation_runs WHERE scenario_id = ?', (script_id,)
    ).fetchone()
    return None if row[0] is None else float(row[0])


def destinations(db: sqlite3.Connection) -> tuple[str, ...]:
    rows = db.execute('SELECT pattern FROM automation_destinations ORDER BY pattern')
    return tuple(str(row[0]) for row in rows)


def add_destination(db: sqlite3.Connection, pattern: str) -> None:
    with db:
        db.execute('INSERT OR IGNORE INTO automation_destinations (pattern) VALUES (?)', (pattern,))


def remove_destination(db: sqlite3.Connection, pattern: str) -> None:
    with db:
        db.execute('DELETE FROM automation_destinations WHERE pattern = ?', (pattern,))
