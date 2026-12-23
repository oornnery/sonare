"""Scripts: model, validation, execution (with a fake phone) and the screen."""

from __future__ import annotations

import asyncio
import concurrent.futures
import csv
import json
import queue
import threading
import time
from dataclasses import replace
from datetime import datetime
from types import SimpleNamespace
from typing import Any

import pytest
from ardor.icons import icon_svg
from ardor.tree import UNSET
from simple_phone import AsyncPhone, CallFailed

from sonare.automation import actions, running, runs_compare, store
from sonare.automation.catalog import KINDS, new_step
from sonare.automation.check import dump, load, validate
from sonare.automation.context import StepError
from sonare.automation.model import (
    Ask,
    Script,
    Step,
    cron_matches,
    pattern_allows,
    resolve_inputs,
)
from sonare.automation.runner import Live, Note, execute
from sonare.automation.state import AutomationState
from sonare.automation.summary import CallRow, by_number, to_csv
from sonare.automation.templates import TEMPLATES, build
from sonare.telephony.models import CallChanged, CallInfo

ANY = ('*',)


class FakeCall:
    def __init__(self, phone: FakePhone, target: str) -> None:
        self.phone, self.remote_uri = phone, target
        self.ref = f'fake-{target}'
        self.report: Any = None
        self.code: int | None = None
        self.reason = ''
        self.timeline: list[Any] = []
        self.dtmf_sent, self.dtmf_received = '', ''

    async def answered(self, timeout: float | None = None) -> None:
        await asyncio.sleep(self.phone.ring)
        if self.phone.answer != 200:
            self.code = self.phone.answer
            raise CallFailed(self.phone.answer, 'Busy Here', 'answered')
        self.code, self.reason = 200, 'OK'

    async def hangup(self, timeout: float = 10) -> Any:
        await asyncio.sleep(self.phone.hangup_delay)
        self.report = SimpleNamespace(
            code=self.code, reason=self.reason, connected_seconds=1.5, answer_time_seconds=0.2,
            amd=None, stats=self.phone.stats,
        )  # fmt: skip
        return self.report

    async def dtmf(self, digits: str, method: str = 'rfc4733') -> None:
        self.dtmf_sent += digits

    async def gather(self, length: Any = None, *, timeout: float = 5, finish_on: Any = '#') -> str:
        return self.phone.digits.pop(0) if self.phone.digits else ''

    async def play(self, path: Any) -> None:
        return None


class FakePhone:
    """Only what the steps use from the simple-phone API."""

    def __init__(self, *, answer: int = 200, digits: tuple[str, ...] = ()) -> None:
        self.answer, self.digits = answer, list(digits)
        self.ring, self.hangup_delay = 0.0, 0.0
        self.stats: Any = None
        self.calls: list[FakeCall] = []
        self.settings = SimpleNamespace(amd=False)

    async def dial(self, target: str, headers: Any = None) -> FakeCall:
        call = FakeCall(self, target)
        self.calls.append(call)
        return call


def script(*steps: Step, inputs: tuple[Ask, ...] = (), **fields: Any) -> Script:
    return Script('Teste', (new_step('trigger'), *steps), inputs=inputs, **fields)


def call(*middle: Step, number: str = '1002') -> tuple[Step, ...]:
    return (new_step('number', value=number), new_step('dial'), *middle, new_step('hangup'))


def notes_of(live: Live) -> list[Any]:
    out = []
    while True:
        try:
            out.append(live.notes.get_nowait())
        except queue.Empty:
            return out


def run(sc: Script, phone: FakePhone, patterns=ANY, variables=None, live=None):
    live = live or Live(sc)
    coro = execute(lambda _a: phone, sc, patterns, live, variables or {}, 'a')
    ok = asyncio.run(coro)
    return ok, notes_of(live)


def final(notes: list[Any]) -> Note:
    return [n for n in notes if isinstance(n, Note) and n.index < 0 and n.status != 'info'][-1]


@pytest.fixture(autouse=True)
def no_live_run():
    running._live = None
    yield
    running._live = None


# ---------------------------------------------------------------- authorized destinations


@pytest.mark.parametrize(
    ('pattern', 'target', 'ok'),
    [
        ('10*', '1002', True),
        ('*@pbx.local', 'sip:1002@pbx.local', True),
        ('bob@127.0.0.1:*', 'bob@127.0.0.1:5070', True),
        ('1002@pbx.local', '1002@pbx.local;maddr=203.0.113.9', False),
        ('10*', '10@evil.example', False),
        ('*@pbx.local', 'x@evil.example?h=@pbx.local', False),
        ('*@pbx.local', 'x@evil.example@pbx.local', False),
        ('1*@pbx.local', '1@evil@pbx.local', False),
    ],
)
def test_star_never_crosses_the_at_and_parameters_are_refused(pattern, target, ok) -> None:
    assert pattern_allows(pattern, target) is ok


def test_dial_outside_the_list_fails_before_dialing() -> None:
    phone = FakePhone()
    ok, notes = run(script(*call(number='2000')), phone, patterns=('10*',))

    assert not ok
    assert phone.calls == []
    assert 'fora da lista autorizada' in final(notes).text


def test_without_authorized_destinations_nothing_is_dialed() -> None:
    phone = FakePhone()
    ok, _ = run(script(*call()), phone, patterns=())
    assert not ok
    assert phone.calls == []


# ---------------------------------------------------------------- validation and JSON


def test_every_template_validates_and_the_monitor_needs_its_number() -> None:
    for t in TEMPLATES:
        sc = build(t.id)
        if t.id == 'monitor':
            assert [p.param for p in validate(sc)] == ['value']
            sc = Script(sc.name, (sc.steps[0], sc.steps[1].put('value', '1002'), *sc.steps[2:]))
        assert validate(sc) == (), t.id


def test_every_step_icon_exists_in_lucide() -> None:
    assert all(icon_svg(kind.icon) for kind in KINDS.values())
    assert all(icon_svg(t.icon) for t in TEMPLATES)


def test_validation_points_to_the_step_and_parameter() -> None:
    sc = script(new_step('wait', seconds='abc'), new_step('end'), new_step('goto', target='x'))
    problems = {(p.index, p.param) for p in validate(sc)}
    assert (1, 'seconds') in problems
    assert (2, '') in problems  # End of block without an open block
    assert any(p.index == 3 for p in validate(sc))


def test_json_round_trip_keeps_steps_and_never_comes_active_or_pinned() -> None:
    sc = script(*call(), active=True, pinned=True)
    loaded, cleared = load(dump(sc))
    assert [s.kind for s in loaded.steps] == [s.kind for s in sc.steps]
    assert (loaded.active, loaded.pinned, cleared) == (False, False, 0)


def test_import_clears_audio_paths_so_the_user_picks_them_again() -> None:
    sc = script(*call(new_step('play', wav='/etc/passwd.wav')))
    loaded, cleared = load(dump(sc))
    assert cleared == 1
    assert loaded.steps[3].get('wav') == ''


def test_deeply_nested_json_is_refused_not_crashing() -> None:
    with pytest.raises(ValueError, match='aninhado'):
        load('[' * 50_000 + ']' * 50_000)


# ---------------------------------------------------------------- inputs and variables


def test_inputs_resolve_with_defaults_and_refuse_missing_or_bad_counts() -> None:
    asks = (Ask('numeros', 'Números', many=True), Ask('vezes', 'Vezes', 'count', '5'))
    assert resolve_inputs(asks, {'numeros': '1001\n1002'}) == {
        'numeros': '1001, 1002',
        'vezes': '5',
    }
    with pytest.raises(ValueError, match='Números: preencha'):
        resolve_inputs(asks, {})
    with pytest.raises(ValueError, match='inteiro'):
        resolve_inputs(asks, {'numeros': '1', 'vezes': 'x'})


def test_resolved_values_are_validated_again_before_each_step() -> None:
    sc = script(new_step('wait', seconds='${s}'))
    ok, notes = run(sc, FakePhone(), variables={'s': 'abc'})
    assert not ok
    assert 'Segundos' in final(notes).text

    ok, notes = run(script(new_step('wait', seconds='${nada}')), FakePhone())
    assert not ok
    assert 'não definida' in final(notes).text


# ---------------------------------------------------------------- execution


def test_number_list_repeats_the_rest_of_the_script_per_number() -> None:
    phone = FakePhone()
    ok, notes = run(script(*call(number='${numeros}')), phone, variables={'numeros': '1001, 1002'})
    assert ok, final(notes)
    assert [c.remote_uri for c in phone.calls] == ['1001', '1002']
    assert all(c.report is not None for c in phone.calls)
    rows = {r.n: r for r in notes if isinstance(r, CallRow)}
    assert [r.status for r in rows.values()] == ['passed', 'passed']


def test_repeat_in_parallel_keeps_going_and_summarizes_failures() -> None:
    phone = FakePhone(answer=486)
    sc = script(
        new_step('number', value='1002'),
        new_step('repeat', times='3', parallel='3', keep_going='1'),
        new_step('dial'),
        new_step('hangup'),
        new_step('end'),
    )
    ok, notes = run(sc, phone)
    assert not ok
    assert len(phone.calls) == 3
    assert '3 de 3 falharam' in final(notes).text


def test_if_block_skips_its_body_when_false() -> None:
    sc = script(
        new_step('set_var', name='x', value='a'),
        new_step('if', left='${x}', op='igual', right='b'),
        new_step('wait', seconds='0'),
        new_step('end'),
    )
    ok, notes = run(sc, FakePhone())
    assert ok
    assert any(n.index == 3 and n.status == 'skipped' for n in notes if isinstance(n, Note))


def test_menu_jumps_to_the_labeled_step() -> None:
    phone = FakePhone(digits=('2',))
    sc = script(
        *call(
            new_step('menu', options='1:vendas, 2:suporte'),
            new_step('send_dtmf', 'vendas', digits='1'),
            new_step('goto', target='fim'),
            new_step('send_dtmf', 'suporte', digits='2'),
            new_step('wait', 'fim', seconds='0'),
        )
    )
    ok, notes = run(sc, phone)
    assert ok, final(notes)
    assert phone.calls[0].dtmf_sent == '2'


def test_retry_runs_the_whole_script_again() -> None:
    phone = FakePhone(answer=503)
    sc = Script('T', (new_step('trigger', retries='2'), *call()))
    ok, notes = run(sc, phone)
    assert not ok
    assert len(phone.calls) == 3
    assert sum(n.status == 'reset' for n in notes if isinstance(n, Note)) == 2


def test_call_limit_stops_the_run() -> None:
    phone = FakePhone()
    sc = script(new_step('number', value='1001, 1002, 1003', each='1'), new_step('dial'),
                new_step('hangup'), max_calls=2)  # fmt: skip
    ok, notes = run(sc, phone)
    assert not ok
    assert len(phone.calls) == 2
    assert 'limite de 2 chamadas' in final(notes).text


def test_unmeasured_rtp_passes_quality_without_inventing_numbers() -> None:
    ok, notes = run(script(*call(new_step('quality'))), FakePhone())
    assert ok
    assert any(n.text == 'sem RTP ainda' for n in notes if isinstance(n, Note))


def test_quality_detail_and_error_use_the_decimal_comma() -> None:
    stats = SimpleNamespace(mos=4.216, rx_packets=99, rx_lost=1, rx_loss_percent=1.0)
    call_ = SimpleNamespace(report=SimpleNamespace(stats=stats))
    ctx: Any = SimpleNamespace(need_call=lambda _label: call_)

    assert asyncio.run(actions.quality(ctx, {'min_mos': '3.5', 'max_loss': '3'})) == (
        'MOS 4,22 · perda 1,0 %'
    )
    with pytest.raises(StepError, match=r'^perda 1,0 % acima de 0,5 %$'):
        asyncio.run(actions.quality(ctx, {'min_mos': '3.5', 'max_loss': '0.5'}))


def test_second_cancel_does_not_interrupt_the_cleanup() -> None:
    phone = FakePhone()
    phone.hangup_delay = 0.3
    sc = script(*call(new_step('wait', seconds='30')))
    live = Live(sc)
    result: dict[str, Any] = {}

    def go() -> None:
        result['ok'] = asyncio.run(execute(lambda _a: phone, sc, ANY, live, {}, 'a'))

    worker = threading.Thread(target=go)
    worker.start()
    deadline = time.monotonic() + 5
    while not phone.calls and time.monotonic() < deadline:
        time.sleep(0.01)
    time.sleep(0.05)
    live.cancel()
    time.sleep(0.1)  # the cleanup is hanging up the call
    live.cancel()
    assert live.loop is not None
    assert live.task is not None
    live.loop.call_soon_threadsafe(live.task.cancel)  # even a raw cancellation
    worker.join(10)

    assert result['ok'] is False
    assert phone.calls[0].report is not None
    assert final(notes_of(live)).status == 'failed'


# ---------------------------------------------------------------- cron and Summary


def test_cron_matches_the_minute_and_refuses_garbage() -> None:
    assert cron_matches('*/15 9-18 * * 1-5', datetime(2026, 12, 14, 10, 30))
    assert not cron_matches('*/15 9-18 * * 1-5', datetime(2026, 12, 14, 10, 31))
    assert not cron_matches('*/15 9-18 * * 1-5', datetime(2026, 12, 13, 10, 30))  # Sunday
    with pytest.raises(ValueError, match='fora de 0-59'):
        cron_matches('61 * * * *', datetime(2026, 12, 14))


def test_summary_groups_by_number_and_csv_uses_decimal_comma() -> None:
    rows = (
        CallRow(1, '1001', 'a', 0, 'passed', 200, 'OK', 10.0, mos=4.2),
        CallRow(2, '1001', 'a', 0, 'failed', 486, 'Busy'),
        CallRow(3, '1002', 'a', 0, 'passed', 200, 'OK', 5.0, mos=3.9),
    )
    groups = {g.number: g for g in by_number(rows)}
    assert (groups['1001'].calls, groups['1001'].answered) == (2, 1)
    lines = to_csv(rows).splitlines()
    assert len(lines) == 4
    assert lines[0].startswith('#;Número;Conta;Início;Resultado')
    assert '4,20' in lines[1]


def test_run_csv_in_english_has_commas_points_and_no_formula_from_the_network(monkeypatch) -> None:
    monkeypatch.setattr('sonare.i18n.current', 'en')
    row = CallRow(1, '1001', 'a', 0, 'failed', 486, '=HYPERLINK("x")', 10.0, mos=4.2)
    _, line = csv.reader(to_csv((row,)).splitlines())
    assert line[6] == '\'=HYPERLINK("x")'
    assert line[7:9] == ['10.0', '4.20']


# ---------------------------------------------------------------- screen


def pick_file(desk, key: str, answer) -> None:
    desk.ui.transport.file_answers.append(answer)
    desk.ui.click(key)
    time.sleep(0.05)  # Ardor delivers the dialog response on another thread
    desk.ui.settle()


def open_template(desk, template: str = 'call') -> Script:
    desk.ui.navigate('automation')
    desk.ui.click('scr-new')
    desk.ui.click(f'tpl-{template}')
    work = desk.state.automation.work
    assert isinstance(work, Script)
    return work


def click_card(desk, index: int) -> None:
    node = desk.ui.find('flow')
    desk.ui.send(node, list(node.events)[index], None)


def test_scripts_page_shows_no_templates_until_new_script_is_clicked(desk) -> None:
    desk.ui.navigate('automation')
    with pytest.raises(LookupError):
        desk.ui.find('tpl-call')

    desk.ui.click('scr-new')

    assert desk.ui.find('tpl-call') is not None


def test_blank_option_creates_an_empty_script_and_opens_the_editor(desk) -> None:
    sc = open_template(desk, 'blank')

    assert sc.name == 'Novo script'
    assert len(sc.steps) == 1
    assert desk.state.automation.current == sc.id


def test_template_becomes_a_saved_editable_copy(desk) -> None:
    sc = open_template(desk)

    assert sc.name == 'Ligar'
    assert store.scripts(desk.store.db)[0].id == sc.id
    assert desk.ui.toasts[-1] == 'Script criado'
    assert 'Tudo salvo' in desk.ui.texts()


def test_palette_inserts_after_the_selected_step_and_undo_redo(desk) -> None:
    sc = open_template(desk)
    click_card(desk, 1)  # Number
    desk.ui.click('pal-wait')
    kinds = [s.kind for s in desk.state.automation.work.steps]
    assert kinds[:4] == ['trigger', 'number', 'wait', 'dial']
    assert desk.state.automation.dirty()

    desk.ui.click('scr-undo')
    assert desk.state.automation.work.steps == sc.steps
    desk.ui.click('scr-redo')
    desk.ui.click('scr-save')
    assert [s.kind for s in store.scripts(desk.store.db)[0].steps] == kinds
    assert desk.ui.toasts[-1] == 'Script salvo'


def test_discard_returns_to_the_saved_script(desk) -> None:
    sc = open_template(desk)
    desk.ui.click('pal-wait')
    desk.ui.click('scr-discard')
    assert desk.state.automation.work == sc
    assert desk.ui.toasts[-1] == 'Alterações descartadas'


def test_zoom_buttons_step_within_limits_and_fit_resets(desk) -> None:
    open_template(desk)
    for _ in range(6):
        desk.ui.click('scr-zoom-out')
    assert desk.state.automation.zoom == 0.5
    desk.ui.click('scr-zoom-in')
    assert desk.state.automation.zoom == 0.75
    desk.ui.click('scr-zoom-fit')
    assert desk.state.automation.zoom == 1.0


def test_step_properties_edit_reorder_and_remove(desk) -> None:
    open_template(desk)
    work = desk.state.automation.work
    wait = work.steps[3]
    click_card(desk, 3)
    desk.ui.type(f'p-{wait.id}-seconds', '7')
    assert desk.state.automation.work.steps[3].get('seconds') == '7'
    desk.ui.click('step-up')
    assert desk.state.automation.work.steps[2].id == wait.id
    desk.ui.click('step-remove')
    assert wait.id not in {s.id for s in desk.state.automation.work.steps}


def drop(desk, *parts: str) -> None:
    desk.ui.send('flow', 'reorder', json.dumps(parts))


def test_dragging_a_step_card_moves_it_and_the_trigger_stays_on_top(desk) -> None:
    open_template(desk)
    ids = [s.id for s in desk.state.automation.work.steps]

    drop(desk, ids[3], ids[1], 'before')
    assert [s.id for s in desk.state.automation.work.steps] == [
        ids[0],
        ids[3],
        ids[1],
        ids[2],
        *ids[4:],
    ]

    drop(desk, ids[3], ids[2], 'after')
    assert [s.id for s in desk.state.automation.work.steps] == ids

    for refused in (
        (ids[0], ids[2], 'after'),
        (ids[2], 'gone', 'after'),
        (ids[2], ids[2], 'after'),
    ):
        drop(desk, *refused)
    drop(desk, ids[2], ids[0], 'before')  # nothing goes above the trigger
    assert [s.id for s in desk.state.automation.work.steps] == [ids[0], ids[2], ids[1], *ids[3:]]


def test_audio_path_only_comes_from_the_file_picker(desk, tmp_path) -> None:
    open_template(desk)
    click_card(desk, 2)
    desk.ui.click('pal-play')
    play = desk.state.automation.work.steps[3]
    desk.state.automation.set_param('wav', '/etc/shadow.wav')  # no typed path
    assert desk.state.automation.work.steps[3].get('wav') == ''

    audio = tmp_path / 'menu.wav'
    pick_file(desk, f'p-{play.id}-wav-pick', (str(audio),))
    assert desk.state.automation.work.steps[3].get('wav') == str(audio)


def test_pin_shows_the_script_on_home_and_asks_its_inputs(desk) -> None:
    sc = open_template(desk)
    desk.ui.change('scr-pin', True)
    assert store.scripts(desk.store.db)[0].pinned

    desk.ui.navigate('home')
    desk.ui.click(f'pinned-run-{sc.id}')
    assert desk.state.automation.dialog == 'ask'
    desk.ui.click('scr-ask-run')
    assert desk.state.automation.ask_error == 'Números: preencha'


def test_destinations_are_kept_and_unsafe_patterns_refused(desk) -> None:
    desk.ui.navigate('automation')
    desk.ui.click('scr-destinations')
    desk.ui.type('auto-pattern', '*@pbx.test')
    desk.ui.click('auto-add-pattern')
    desk.ui.type('auto-pattern', '1002;maddr=x')
    desk.ui.click('auto-add-pattern')

    assert store.destinations(desk.store.db) == ('*@pbx.test',)
    desk.ui.click('unpattern-*@pbx.test')
    assert store.destinations(desk.store.db) == ()


def test_import_never_comes_active(desk, tmp_path) -> None:
    good = tmp_path / 'script.json'
    good.write_text(dump(Script('Importado', (new_step('trigger', mode='interval'),), active=True)))
    desk.ui.navigate('automation')
    pick_file(desk, 'scr-import', (str(good),))
    imported = desk.state.automation.work
    assert imported is not None
    assert imported.active is False

    bad = tmp_path / 'bad.json'
    bad.write_text(json.dumps({'format': 'sonare-script', 'steps': [{'kind': 'shell'}]}))
    desk.ui.click('scr-back')
    pick_file(desk, 'scr-import', (str(bad),))
    assert desk.ui.toasts[-1] == 'Script não importado'


def fake_engine_run(desk, monkeypatch, phone: FakePhone) -> None:
    def run_here(work):
        future: concurrent.futures.Future[Any] = concurrent.futures.Future()

        def go() -> None:
            try:
                future.set_result(asyncio.run(work(SimpleNamespace(phone=lambda _a: phone))))
            except BaseException as exc:  # returned by the future, like the engine
                future.set_exception(exc)

        threading.Thread(target=go).start()
        return future

    monkeypatch.setattr(desk.engine, 'run', run_here, raising=False)


def handler(desk, fn, value: Any = None) -> None:
    session = desk.ui.session
    session.submit(session.apply_handler, fn, UNSET, UNSET if value is None else value).result()
    desk.ui.settle()


def run_from_ui(desk, numbers: str) -> None:
    desk.ui.click('scr-run')
    desk.ui.type('ask-numeros', numbers)
    desk.ui.click('scr-ask-run')
    deadline = time.monotonic() + 10
    while running.running() and time.monotonic() < deadline:
        time.sleep(0.05)
        handler(desk, AutomationState.drain)


def test_run_keeps_history_and_exports_the_chosen_run_as_csv(desk, monkeypatch, tmp_path) -> None:
    phone = FakePhone()
    fake_engine_run(desk, monkeypatch, phone)
    desk.ui.navigate('automation')
    store.add_destination(desk.store.db, '10*@10.0.0.5')
    wait = open_template(desk).steps[3]
    click_card(desk, 3)
    desk.ui.type(f'p-{wait.id}-seconds', '0')
    desk.ui.click('scr-save')

    run_from_ui(desk, '1001@10.0.0.5')
    run_from_ui(desk, '1001@10.0.0.5\n1002@10.0.0.5')

    last = desk.state.automation.last
    assert last.ok is True, last
    assert len(phone.calls) == 3
    runs = store.runs(desk.store.db)
    assert [len(r.calls) for r in runs] == [2, 1]
    out = tmp_path / 'primeira.csv'
    desk.ui.transport.file_answers.append(str(out))
    handler(desk, AutomationState.ask_csv, runs[1].id)  # the oldest, not the shown one
    time.sleep(0.05)
    desk.ui.settle()
    assert len(out.read_text(encoding='utf-8').splitlines()) == 2  # header + 1 call

    desk.ui.click('scr-panel')
    for tab, table in (('steps', 'scr-steps'), ('calls', 'scr-calls'), ('summary', 'scr-numbers')):
        desk.ui.change('scr-run-tabs', tab)
        assert desk.ui.find(table)
    desk.ui.change('scr-run-tabs', 'compare')
    desk.ui.change('scr-compare-with', str(runs[1].id))
    assert desk.ui.find('scr-compare')


def test_comparing_runs_lists_only_the_steps_that_differ() -> None:
    call, end = store.StepView(0, 'Call', 'passed'), store.StepView(1, 'End', 'passed')
    run = store.RunRecord('s', 'S', 1.0, 2.0, True, steps=(call, end), id=2)
    other = replace(run, ok=False, id=1, steps=(call, replace(end, status='failed', detail='busy')))
    (row,) = runs_compare.steps(run, other)
    assert row.what == '2. End'
    assert row.there.endswith('busy')
    assert [r.same for r in runs_compare.rows(run, other)] == ['≠', '=', '=', '=', '≠']


def test_call_a_script_dials_is_marked_with_the_script_id_for_the_history(
    desk, monkeypatch
) -> None:
    fake_engine_run(desk, monkeypatch, FakePhone())
    sc = open_template(desk)
    store.add_destination(desk.store.db, '10*@10.0.0.5')
    click_card(desk, 3)
    desk.ui.type(f'p-{sc.steps[3].id}-seconds', '0')
    desk.ui.click('scr-save')

    run_from_ui(desk, '1001@10.0.0.5')

    assert list(desk.engine._scripted.values()) == [sc.id]


def test_incoming_call_runs_only_a_script_switched_on_by_the_user(desk, monkeypatch) -> None:
    started: list[str] = []

    def record(work):
        coro = work(SimpleNamespace(phone=lambda _a: FakePhone()))
        started.append(coro.__name__)
        coro.close()
        return concurrent.futures.Future()

    monkeypatch.setattr(desk.engine, 'run', record, raising=False)
    sc = open_template(desk, 'ivr')
    ring = CallChanged(CallInfo('r1', 'a', incoming=True, remote='sip:x@y', state='INCOMING'))
    desk.emit(ring)
    assert started == []  # the model is born disabled

    desk.ui.change('scr-active', True)
    desk.ui.click('scr-save')
    assert store.scripts(desk.store.db)[0].active
    assert started == ['watch']
    desk.emit(CallChanged(CallInfo('r2', 'a', incoming=True, remote='sip:x@y', state='INCOMING')))
    assert started == ['watch', 'execute']
    assert desk.state.automation.last.scenario_id == sc.id


def test_duplicate_comes_switched_off_with_a_new_id(desk) -> None:
    sc = open_template(desk)
    desk.ui.change('scr-active', True)
    desk.ui.click('scr-save')
    desk.ui.click('scr-back')
    handler(desk, AutomationState.duplicate_script, sc.id)
    copy = desk.state.automation.work
    assert copy.id != sc.id
    assert (copy.active, copy.name) == (False, 'Ligar (cópia)')


# ---------------------------------------------------------------- for real


@pytest.mark.sip
def test_call_template_passes_end_to_end_between_two_local_accounts() -> None:
    from sonare.telephony.engine import SipEngine
    from sonare.telephony.models import Account

    engine = SipEngine(audio=False, sip_port=15470)
    alice = Account(id='alice', label='A', server='127.0.0.1', user='alice', register=False)
    bob = Account(id='bob', label='B', server='127.0.0.1', user='bob', register=False)
    engine.start([(alice, None), (bob, None)])
    try:
        deadline = time.monotonic() + 15
        while 'bob' not in engine._phones and time.monotonic() < deadline:
            time.sleep(0.05)

        async def answer_everything(phone: AsyncPhone) -> None:
            async for event in phone.events(AsyncPhone.Incoming):
                await event.call.answer()

        engine.run(lambda e: answer_everything(e.phone('bob')))
        target = engine._phones['bob'].uri
        sc = build('call')
        assert validate(sc, {'alice', 'bob'}) == ()
        live = Live(sc)

        ok = engine.run(
            lambda e: execute(e.phone, sc, ('bob@127.0.0.1:*',), live, {'numeros': target}, 'alice')
        ).result(timeout=40)

        notes = notes_of(live)
        assert ok, [n.text for n in notes if isinstance(n, Note)]
        assert final(notes).text.endswith('passos ok')
    finally:
        engine.stop()


def test_webhook_step_posts_json_and_fails_on_an_error_answer() -> None:
    import http.server
    import json as jsonlib
    import threading

    from sonare.automation import actions
    from sonare.automation.context import StepError

    got: list[dict[str, Any]] = []

    class Hook(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            got.append(jsonlib.loads(self.rfile.read(int(self.headers['Content-Length']))))
            self.send_response_only(500 if self.path == '/bad' else 204)
            self.end_headers()

    server = http.server.HTTPServer(('127.0.0.1', 0), Hook)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}'
    ctx: Any = SimpleNamespace(run=SimpleNamespace(script=SimpleNamespace(name='lab')),
                               number='1002', vars={})  # fmt: skip
    try:
        step = {'url': f'{base}/ok', 'text': 'feito', 'secret': ''}
        assert asyncio.run(actions.webhook(ctx, step)).startswith('204')
        assert got[0]['data'] == {'script': 'lab', 'number': '1002', 'text': 'feito'}
        with pytest.raises(StepError, match='500'):
            asyncio.run(actions.webhook(ctx, {**step, 'url': f'{base}/bad'}))
        with pytest.raises(StepError):
            asyncio.run(actions.webhook(ctx, {**step, 'url': 'file:///etc/passwd'}))
    finally:
        server.shutdown()


def test_registration_trigger_summary_shows_the_account_name(desk) -> None:
    from sonare.automation.catalog import new_step, summary
    from sonare.telephony.models import Account

    desk.store.save_account(Account(id='a1', label='Lab', server='pbx', user='100'))
    step = new_step('trigger', mode='registered', on_account='a1')

    assert summary(step).startswith('registro: Lab')
    assert summary(new_step('trigger', mode='registered', on_account='gone')).startswith(
        'registro: gone'
    )
