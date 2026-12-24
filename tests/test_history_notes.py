"""History: notes and tags, scripts filter, period, scoped clearing and the summary."""

import csv
import json
import sqlite3
import time
from dataclasses import replace
from datetime import date, datetime, timedelta
from datetime import time as clock

from ardor.tree import UNSET, iter_nodes

from sonare.desk.state import HISTORY_ROWS
from sonare.diagnostics.state import DiagState
from sonare.state import Sonare
from sonare.storage import Store
from sonare.telephony.models import CallEnded
from sonare.ui.history_notes import clean
from test_diagnostics import RECORD

DAY = 86400.0


def add(desk, ref: str, **fields) -> None:
    desk.emit(CallEnded(replace(RECORD, ref=ref, call_id=ref, **fields)))


def run(desk, handler, *args) -> None:
    desk.ui.session.submit(desk.ui.session.apply_handler, handler, *args).result()
    desk.ui.settle()


def listed(desk) -> set[str]:
    """The `ref`s of the calls the list shows."""
    found: set[str] = set()
    for r in desk.state.history:
        try:
            desk.ui.find(f'record-{r.id}')
        except LookupError:
            continue
        found.add(r.ref)
    return found


def id_of(desk, ref: str) -> int:
    return next(r.id for r in desk.state.history if r.ref == ref)


def noon(days_ago: int) -> float:
    return datetime.combine(date.today() - timedelta(days=days_ago), clock(12)).timestamp()


def write_notes(desk, ref: str, notes: str, tags: str) -> None:
    desk.ui.navigate('history')
    desk.ui.click(f'record-{id_of(desk, ref)}')
    desk.ui.change('trace-tab', 'notes')
    desk.ui.type('call-notes', notes)
    desk.ui.type('call-tags', tags)
    desk.ui.click('save-notes')


# ---------------------------------------------------------------- filters and CSV


def test_filters_button_counts_what_is_on_and_clears_it(desk) -> None:
    add(desk, 'made')
    add(desk, 'received', incoming=True)
    desk.ui.navigate('history')
    desk.ui.change('history-way', 'in')
    assert listed(desk) == {'received'}
    assert 'Filtros · 1' in json.dumps(desk.ui.tree.to_json(), ensure_ascii=False)
    desk.ui.click('history-reset')
    assert listed(desk) == {'made', 'received'}


def test_the_list_draws_more_calls_as_it_scrolls(desk) -> None:
    for n in range(HISTORY_ROWS + 5):
        add(desk, f'c{n}', started_at=RECORD.started_at + n)
    desk.ui.navigate('history')
    assert len(listed(desk)) == HISTORY_ROWS

    scroll = next(
        n for n in iter_nodes(desk.ui.tree) if n.kind == 'scroll' and 'scroll' in n.events
    )
    desk.ui.send(scroll, 'scroll', {'top': 900, 'at_top': False, 'at_bottom': True})
    assert len(listed(desk)) == HISTORY_ROWS + 5
    desk.ui.send(scroll, 'scroll', {'top': 0, 'at_top': True, 'at_bottom': False})
    assert len(listed(desk)) == HISTORY_ROWS

    run(desk, DiagState.open_record, UNSET, id_of(desk, 'c0'))
    assert len(listed(desk)) == HISTORY_ROWS + 5  # the open call is the oldest one


def test_the_history_opens_short_again_after_a_long_scroll(desk) -> None:
    for n in range(HISTORY_ROWS * 3):
        add(desk, f'c{n}', started_at=noon(0) - n)
    desk.ui.navigate('history')
    nodes = iter_nodes(desk.ui.tree)
    scroll = next(n for n in nodes if n.kind == 'scroll' and 'scroll' in n.events)
    desk.ui.send(scroll, 'scroll', {'top': 900, 'at_top': False, 'at_bottom': True})
    run(desk, Sonare.pump)
    assert len(listed(desk)) == HISTORY_ROWS * 2  # the timer leaves the open page alone

    desk.ui.navigate('home')
    run(desk, Sonare.pump)
    desk.ui.navigate('history')
    assert len(listed(desk)) == HISTORY_ROWS


def test_the_end_of_the_list_adds_calls_with_an_old_one_open(desk) -> None:
    for n in range(HISTORY_ROWS * 4):
        add(desk, f'c{n}', started_at=noon(0) - n)
    desk.ui.navigate('history')
    run(desk, DiagState.open_record, UNSET, id_of(desk, 'c129'))
    assert len(listed(desk)) == 130 + HISTORY_ROWS

    nodes = iter_nodes(desk.ui.tree)
    scroll = next(n for n in nodes if n.kind == 'scroll' and 'scroll' in n.events)
    desk.ui.send(scroll, 'scroll', {'top': 900, 'at_top': False, 'at_bottom': True})
    assert len(listed(desk)) == HISTORY_ROWS * 4


def test_csv_has_the_listed_calls_and_no_formula_from_the_network(desk, tmp_path) -> None:
    add(desk, 'made', reason='=cmd()')
    add(desk, 'received', incoming=True)
    desk.ui.navigate('history')
    desk.ui.change('history-way', 'out')
    target = tmp_path / 'calls.csv'
    desk.ui.transport.file_answers.append(str(target))
    desk.ui.click('export-history')
    time.sleep(0.05)
    desk.ui.settle()
    header, row = csv.reader(target.read_text(encoding='utf-8-sig').splitlines())
    assert header[:3] == ['Início', 'Direção', 'Número']
    assert (row[1], row[6], row[-1]) == ('Feita', "'=cmd()", 'made')


# ---------------------------------------------------------------- notes and tags


def test_notes_and_tags_are_saved_with_the_call_and_found_by_the_search(desk) -> None:
    add(desk, 'a')
    add(desk, 'b')
    write_notes(desk, 'a', 'Eco forte no início', ' eco ,cliente,, ECO ')

    saved = next(r for r in desk.store.calls() if r.ref == 'a')
    assert (saved.notes, saved.tags) == ('Eco forte no início', 'eco, cliente')
    assert next(r for r in desk.state.history if r.ref == 'a').tags == 'eco, cliente'
    assert 'cliente' in str(desk.ui.tree.to_json())  # the tag appears on the list row

    desk.ui.type('search', 'cliente')
    assert listed(desk) == {'a'}
    desk.ui.type('search', 'forte')
    assert listed(desk) == {'a'}
    desk.ui.type('search', '')
    assert listed(desk) == {'a', 'b'}


def test_reopening_a_call_shows_its_saved_notes(desk) -> None:
    add(desk, 'a')
    add(desk, 'b')
    write_notes(desk, 'a', 'lembrar de ligar', 'retorno')
    desk.ui.click(f'record-{id_of(desk, "b")}')
    assert desk.state.diag.note.value == ''
    desk.ui.click(f'record-{id_of(desk, "a")}')
    assert (desk.state.diag.note.value, desk.state.diag.note_tags.value) == (
        'lembrar de ligar',
        'retorno',
    )


def test_too_many_or_too_long_tags_are_refused_and_nothing_is_saved(desk) -> None:
    add(desk, 'a')
    write_notes(desk, 'a', 'x', ', '.join(f'tag{n}' for n in range(21)))
    assert desk.store.calls()[0].notes == ''
    assert 'No máximo 20 etiquetas por chamada' in desk.ui.toasts
    for notes, tags in (('x' * 4001, ''), ('', 'y' * 33)):
        try:
            clean(notes, tags)
        except ValueError:
            continue
        raise AssertionError('devia recusar')


def test_old_database_without_the_new_columns_migrates_and_keeps_its_calls(tmp_path) -> None:
    path = tmp_path / 'sonare.db'
    db = sqlite3.connect(path)
    db.execute(
        'CREATE TABLE calls (id INTEGER PRIMARY KEY, ref TEXT, account_id TEXT, account_label TEXT,'
        ' incoming INTEGER, remote TEXT, started_at REAL, answered_at REAL, ended_at REAL,'
        ' duration REAL, code INTEGER, reason TEXT, call_id TEXT, codec TEXT, mos REAL,'
        ' answer_time REAL)'
    )
    db.execute(
        "INSERT INTO calls VALUES (1, 'r', 'a', 'A', 0, 'sip:1002@h', 1, 2, 3, 1, 200, 'OK',"
        " 'cid', NULL, NULL, NULL)"
    )
    db.commit()
    db.close()

    store = Store(path)
    (old,) = store.calls()
    assert (old.call_id, old.notes, old.tags, old.script, old.recording) == ('cid', '', '', '', '')
    store.set_notes(1, 'nota', 'a, b')
    store.close()
    assert Store(path).calls()[0].tags == 'a, b'


# ---------------------------------------------------------------- scripts


def test_scripts_filter_shows_only_the_calls_a_script_placed(desk) -> None:
    add(desk, 'manual')
    add(desk, 'scripted', script='abc123')
    desk.ui.navigate('history')
    assert listed(desk) == {'manual', 'scripted'}
    desk.ui.change('history-filter', 'scripts')
    assert listed(desk) == {'scripted'}
    assert '"text": "script"' in json.dumps(desk.ui.tree.to_json())


def test_a_call_dialed_by_a_script_is_marked_with_the_script_id(desk) -> None:
    desk.engine.mark_script('c9', 'abc123')
    assert desk.engine._scripted == {'c9': 'abc123'}  # `_ended` stores this in CallRecord.script


# ---------------------------------------------------------------- period


def test_each_date_preset_keeps_only_the_calls_in_its_period(desk) -> None:
    for days in (0, 1, 3, 10, 40):
        add(desk, f'd{days}', started_at=noon(days))
    desk.ui.navigate('history')
    everything = {'d0', 'd1', 'd3', 'd10', 'd40'}
    assert desk.state.desk.history_range == 'all'
    assert listed(desk) == everything
    for preset, expected in (
        ('today', {'d0'}),
        ('yesterday', {'d1'}),
        ('7', {'d0', 'd1', 'd3'}),
        ('30', {'d0', 'd1', 'd3', 'd10'}),
        ('all', everything),
    ):
        desk.ui.change('history-range', preset)
        assert listed(desk) == expected, preset


def test_custom_period_takes_both_ends_inclusive(desk) -> None:
    for days in (1, 3, 10, 40):
        add(desk, f'd{days}', started_at=noon(days))
    desk.ui.navigate('history')
    desk.ui.change('history-range', 'custom')
    assert len(listed(desk)) == 4  # without both dates, everything applies
    first, last = (date.today() - timedelta(days=n) for n in (10, 3))
    desk.ui.change('history-dates', [first.isoformat(), last.isoformat()])
    assert listed(desk) == {'d3', 'd10'}


# ---------------------------------------------------------------- clear


def clear_older_than(desk, days: str) -> None:
    desk.ui.navigate('history')
    desk.ui.click('clear-history')
    desk.ui.change('older', days)
    desk.ui.click('confirm-clear')


def test_clearing_older_than_a_week_keeps_the_newer_calls_and_deletes_old_recordings(desk) -> None:
    wav = desk.folder / 'recordings' / 'old.wav'
    wav.parent.mkdir(parents=True, exist_ok=True)
    wav.write_bytes(b'RIFF')
    now = time.time()
    add(desk, 'new', started_at=now - DAY)
    add(desk, 'old', started_at=now - 10 * DAY, recording=str(wav))

    clear_older_than(desk, '7')

    assert [r.ref for r in desk.state.history] == ['new']
    assert [r.ref for r in desk.store.calls()] == ['new']
    assert not wav.exists()
    assert desk.state.desk.history_clear is False


def test_clearing_everything_empties_the_history(desk) -> None:
    add(desk, 'a')
    add(desk, 'b', started_at=time.time())
    clear_older_than(desk, '0')
    assert desk.state.history == ()
    assert desk.store.calls() == ()


# ---------------------------------------------------------------- summary


def test_copy_summary_puts_the_key_fields_in_the_clipboard(desk) -> None:
    add(desk, 'a', mos=4.2, codec='PCMA', started_at=noon(0))
    desk.ui.navigate('history')
    desk.ui.click(f'record-{id_of(desk, "a")}')
    items = desk.ui.find(f'more-{id_of(desk, "a")}').props['items']
    index = next(i for i, item in enumerate(items) if item.get('text') == 'Copiar resumo')
    desk.ui.send(f'more-{id_of(desk, "a")}', f'item:{index}')

    text = next(p[1] for p in desk.ui.patches if p[0] == 'copy' and 'Call-ID' in p[1])
    for expected in (
        'Para: 1002@pbx.test',
        'Conta: Direto (IP ou URI)',
        'Direção: Feita',
        f'Início: {date.today():%d/%m/%Y} 12:00:00',
        'Duração: 00:30',
        'Resultado: 200 OK',
        'Codec: PCMA',
        'MOS: 4,20',
        'Call-ID: a',
    ):
        assert expected in text.splitlines(), expected
    assert 'Jitter' not in text  # what was not measured does not become zero
