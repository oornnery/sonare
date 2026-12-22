"""The Accounts page and the editor, over the fake engine."""

import json
from dataclasses import replace
from typing import override

import pytest

from sonare.runtime import rt
from sonare.settings import variables as vars_mod
from sonare.settings.webhooks import Webhook, save_all
from sonare.state import Sonare
from sonare.telephony.models import (
    DIRECT,
    AccountOpened,
    CallChanged,
    CallInfo,
    EngineStarted,
    RegistrationChanged,
    RequestResult,
)
from sonare.vault import Vault

RUNNING = EngineStarted(('PCMA/8000/1',), '0.1.25')
INCOMING = CallInfo('c1', DIRECT, True, 'sip:9@h', 'INCOMING', started_at=1.0)


def add(desk, password='segredo', **typed):  # noqa: S107 - test password
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    fields = {'f-server': 'pbx.test', 'f-user': '1001', 'f-password': password} | typed
    for key, value in fields.items():
        desk.ui.type(key, value)
    desk.ui.click('f-save')
    return desk.state.accounts[-1].account


def run(desk, handler, *args) -> None:
    desk.ui.session.submit(desk.ui.session.apply_handler, handler, *args).result()
    desk.ui.settle()


def test_advanced_starts_closed_counts_changes_and_opens_on_an_error(desk) -> None:
    def section():
        return desk.ui.find('f-advanced').props

    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.type('f-server', 'pbx.test')
    assert section()['title'] == 'Avançado'  # the essentials do not count
    assert not section()['open']
    desk.ui.type('f-proxy', 'edge.test')
    assert section()['title'] == 'Avançado · 1 opção alterada'
    desk.ui.type('f-port', 'x')
    desk.ui.click('f-save')
    assert desk.state.accounts == ()
    assert section()['open']


def test_filters_count_and_narrow_the_list(desk) -> None:
    first = add(desk, **{'f-label': 'Recepção'})
    second = add(desk, **{'f-label': 'Tronco'})
    desk.emit(RegistrationChanged(first.id, 200, 'OK', True))
    desk.ui.change(f'enabled-{second.id}', False)

    assert 'Prontas 1' in json.dumps(desk.ui.find('account-tab').props, ensure_ascii=False)
    desk.ui.change('account-tab', 'off')
    assert desk.ui.find(f'account-{second.id}')
    texts = desk.ui.texts()
    assert 'desativada' in texts
    desk.ui.change('account-tab', 'all')
    desk.ui.type('account-search', 'recep')
    assert desk.ui.find(f'account-{first.id}')
    with pytest.raises(LookupError):
        desk.ui.find(f'account-{second.id}')


def test_bell_turns_dnd_on_for_one_account_and_the_menu_for_all(desk) -> None:
    account = add(desk)
    desk.ui.click(f'dnd-{account.id}')
    assert desk.store.accounts()[0].dnd
    desk.emit(CallChanged(replace(INCOMING, account_id=account.id)))
    assert desk.engine.commands[-1][:2] == ('reject', 'c1')
    desk.ui.send('accounts-menu', 'item:1')
    assert not desk.store.accounts()[0].dnd


def test_amd_and_rtt_are_off_until_turned_on_in_the_account(desk) -> None:
    account = add(desk)
    assert (account.amd, account.rtt) == (False, False)

    desk.ui.click(f'edit-{account.id}')
    desk.ui.change('f-amd', True)
    desk.ui.change('f-rtt', True)
    desk.ui.click('f-save')

    saved = desk.store.accounts()[0]
    assert (saved.amd, saved.rtt) == (True, True)
    action, reopened, _password = desk.engine.commands[-1]
    assert (action, reopened.amd, reopened.rtt) == ('open account', True, True)


def test_busy_if_in_call_rejects_the_second_incoming_call(desk) -> None:
    account = add(desk)
    desk.ui.click(f'edit-{account.id}')
    desk.ui.change('f-busy_if_in_call', True)
    desk.ui.click('f-save')
    desk.emit(CallChanged(replace(INCOMING, account_id=account.id, state='CONFIRMED')))
    desk.emit(CallChanged(replace(INCOMING, ref='c2', account_id=account.id)))
    assert desk.engine.commands[-1][:2] == ('reject', 'c2')


def test_a_flood_of_incoming_calls_shows_one_toast(desk) -> None:
    desk.emit(*(CallChanged(replace(INCOMING, ref=f'c{i}')) for i in range(5)))
    assert desk.ui.toasts.count('Chamada recebida') == 1


def test_local_account_needs_no_server_and_shows_where_it_listens(desk) -> None:
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.change('f-kind', 'local')
    desk.ui.type('f-label', 'Lab')
    desk.ui.click('f-save')
    account = desk.state.accounts[-1].account
    assert (account.kind, account.server, account.register) == ('local', '127.0.0.1', False)
    desk.emit(AccountOpened(account.id, '0.0.0.0:5071'))
    assert any('local 0.0.0.0:5071' in t for t in desk.ui.texts())


def test_dial_rules_preview_follows_the_form_before_saving(desk) -> None:
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.type('f-dialplan', '<0:+55>xx.')
    desk.ui.click('f-add-rule')
    desk.ui.change('rule-action-0', 'add_suffix')
    desk.ui.type('rule-value-0', '#')
    desk.ui.type('f-prefix', '9')
    desk.ui.type('f-probe', '011 4002')
    assert desk.ui.find('f-preview').props['text'] == '→ 9+55114002#'
    desk.ui.type('f-dialplan', '[2-')
    assert 'falta fechar o [' in desk.ui.find('f-preview').props['text']


def test_disabling_a_rule_in_the_sortable_list_keeps_it_saved_but_off(desk) -> None:
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    for key, value in {'f-server': 'pbx.test', 'f-user': '1001'}.items():
        desk.ui.type(key, value)
    desk.ui.click('f-add-rule')
    desk.ui.click('f-add-rule')
    desk.ui.change('rule-action-1', 'stop')
    desk.ui.change('f-rules-order', ['1'])
    desk.ui.click('f-save')
    rules = desk.store.accounts()[0].dial_rules
    assert [(r.action, r.enabled) for r in rules] == [('stop', True), ('strip_prefix', False)]


def test_monitor_sends_options_and_keeps_the_latency(desk) -> None:
    desk.emit(RUNNING)
    account = add(desk)
    desk.ui.click(f'edit-{account.id}')
    desk.ui.change('f-monitor', True)
    desk.ui.click('f-save')
    run(desk, Sonare.monitor_tick)
    action, account_id, _, target, _, key = desk.engine.commands[-1]
    assert (action, account_id, target) == ('OPTIONS', account.id, 'sip:pbx.test:5060')
    desk.emit(RequestResult(key, 'OPTIONS', target, 200, 'OK', 12.4))
    view = desk.state.accounts[0]
    assert (view.reachable, view.latency_ms) == (True, 12.4)
    sent = len(desk.engine.commands)
    run(desk, Sonare.monitor_tick)  # the interval has not passed yet
    assert len(desk.engine.commands) == sent


def test_trunk_down_logs_and_fires_the_webhook(desk, monkeypatch) -> None:
    fired = []
    monkeypatch.setattr('sonare.settings.webhooks.post', lambda h, e, *a: fired.append(e))
    desk.emit(RUNNING)
    account = add(desk)
    run(desk, add_hook('trunk.down'))
    key = f'monitor:{account.id}'
    desk.emit(RequestResult(key, 'OPTIONS', 'sip:pbx.test', None, 'Sem resposta', None))
    assert fired == ['trunk.down']
    assert desk.state.accounts[0].latency_ms is None


def add_hook(event: str):
    def handler(state) -> None:
        hook = Webhook('h1', 'https://hooks.test/x', (event,))
        save_all(rt().store, (hook,))
        state.prefs.hooks = (hook,)

    return handler


def test_editing_with_remember_off_moves_the_saved_password_to_the_session(desk) -> None:
    calls = []

    class Spy(Vault):
        @override
        def set(self, account_id, password, *, remember):
            calls.append((account_id, password, remember))
            return super().set(account_id, password, remember=remember)

    desk.services.vault = Spy(persistent=False)
    account = add(desk)
    desk.ui.click(f'edit-{account.id}')
    desk.ui.change('f-remember', False)
    desk.ui.click('f-save')
    assert calls[-1] == (account.id, 'segredo', False)


def test_import_never_brings_auto_answer_and_refuses_wrong_types(desk, tmp_path) -> None:
    source = tmp_path / 'contas.json'
    good = {'server': 'a.test', 'user': '1', 'auto_answer': True, 'proxy': 'evil.test'}
    source.write_text(json.dumps([good, {'server': 'b.test', 'user': '2', 'port': True}]), 'utf-8')
    desk.ui.navigate('accounts')
    desk.ui.transport.file_answers.append((str(source),))
    desk.ui.send('accounts-menu', 'item:3')
    desk.ui.settle()
    imported = [v.account for v in desk.state.accounts]
    assert [(a.server, a.auto_answer, a.enabled) for a in imported] == [('a.test', False, False)]


def test_deeply_nested_import_is_refused(desk, tmp_path) -> None:
    source = tmp_path / 'fundo.json'
    source.write_text('[' * 100_000 + ']' * 100_000, 'utf-8')
    desk.ui.navigate('accounts')
    desk.ui.transport.file_answers.append((str(source),))
    desk.ui.send('accounts-menu', 'item:3')
    desk.ui.settle()
    assert 'Importação recusada' in desk.ui.toasts


def ping_result(desk, account, code=200, reason='OK', ms=12.4):
    key = desk.engine.commands[-1][-1]
    desk.emit(RequestResult(key, 'OPTIONS', 'sip:pbx.test', code, reason, ms))


def test_keepalive_switch_flips_and_persists_monitor(desk) -> None:
    account = add(desk)
    desk.ui.navigate('home')
    desk.ui.change('accounts-tab', 'keepalive')
    desk.ui.change(f'monitor-{account.id}', True)
    assert desk.store.accounts()[0].monitor is True
    desk.ui.change(f'monitor-{account.id}', False)
    assert desk.store.accounts()[0].monitor is False


def test_keepalive_ping_sends_one_options_without_a_toast(desk) -> None:
    desk.emit(RUNNING)
    account = add(desk)
    desk.ui.navigate('home')
    desk.ui.change('accounts-tab', 'keepalive')
    sent = len(desk.engine.commands)
    desk.ui.click(f'ping-{account.id}')
    action, _, _, target, _, key = desk.engine.commands[-1]
    assert (len(desk.engine.commands), action, target) == (sent + 1, 'OPTIONS', 'sip:pbx.test:5060')
    assert key.startswith('ping:')
    desk.emit(RequestResult(key, 'OPTIONS', target, 200, 'OK', 12.4))
    assert desk.state.accounts[0].reachable is True
    assert '12 ms' in desk.ui.texts()


def test_ping_history_keeps_the_last_thirty(desk) -> None:
    desk.emit(RUNNING)
    account = add(desk)
    for i in range(35):
        run(desk, Sonare.ping_account, account.id)
        ping_result(desk, account, ms=float(i))
    pings = desk.state.accounts[0].pings
    assert len(pings) == 30
    assert pings[-1].latency_ms == 34.0


def test_ping_is_ignored_while_the_engine_is_stopped(desk) -> None:
    account = add(desk)
    sent = len(desk.engine.commands)
    run(desk, Sonare.ping_account, account.id)
    assert len(desk.engine.commands) == sent


def test_row_shows_the_default_badge_and_the_description(desk) -> None:
    account = add(desk, **{'f-label': 'Recepção', 'f-description': 'Ramal da frente'})
    run(desk, Sonare.choose_outgoing, account.id)

    texts = desk.ui.texts()

    assert 'Padrão' in texts
    assert 'Ramal da frente' in texts


def import_file(desk, tmp_path, rows) -> None:
    source = tmp_path / 'contas.json'
    source.write_text(json.dumps(rows), 'utf-8')
    desk.ui.navigate('accounts')
    desk.ui.transport.file_answers.append((str(source),))
    desk.ui.send('accounts-menu', 'item:3')
    desk.ui.settle()


def test_import_without_id_or_password_gets_an_id_and_a_password_variable(desk, tmp_path) -> None:
    import_file(desk, tmp_path, [{'label': 'Alfa Support', 'server': 'a.test', 'user': '1'}])

    [account] = [v.account for v in desk.state.accounts]
    assert account.id
    assert desk.services.vault.get(account.id) == '${ALFA_SUPPORT_PASSWORD}'
    assert ('ALFA_SUPPORT_PASSWORD', 'secret') in {
        (v.name, v.kind) for v in vars_mod.load(desk.store)
    }
    notes = [p[1].get('description') or '' for p in desk.ui.patches if p[0] == 'toast']
    assert '1 aguardam uma variável de senha' in notes[-1]


def test_import_keeps_an_existing_variable_and_accepts_a_reference(desk, tmp_path) -> None:
    vars_mod.save(desk.store, vars_mod.Variable('TRONCO', 'secret'))
    desk.services.vault.set(vars_mod.secret_key('default', 'TRONCO'), 'x', remember=True)
    rows = [{'server': 'b.test', 'user': '2', 'password': '${TRONCO}'}]

    import_file(desk, tmp_path, rows)

    [account] = [v.account for v in desk.state.accounts]
    assert desk.services.vault.get(account.id) == '${TRONCO}'
    assert desk.services.vault.get(vars_mod.secret_key('default', 'TRONCO')) == 'x'
    assert [v.name for v in vars_mod.load(desk.store)] == ['TRONCO']


def test_bulk_edit_applies_only_the_filled_fields_to_the_selected_accounts(desk) -> None:
    first, second, other = add(desk), add(desk), add(desk)
    desk.ui.change(f'select-{first.id}', True)
    desk.ui.change(f'select-{second.id}', True)
    desk.ui.click('bulk-edit')
    desk.ui.type('bulk-port', '5070')
    desk.ui.change('bulk-enabled', 'off')
    desk.ui.click('bulk-apply')

    saved = {a.id: a for a in desk.store.accounts()}
    assert [(saved[a.id].port, saved[a.id].enabled) for a in (first, second)] == [(5070, False)] * 2
    assert (saved[first.id].server, saved[other.id].port, saved[other.id].enabled) == (
        'pbx.test', 5060, True,
    )  # fmt: skip
    assert desk.services.vault.get(first.id) == 'segredo'  # empty password keeps it


def test_bulk_edit_on_select_all_sets_a_password_reference(desk) -> None:
    accounts = [add(desk), add(desk)]
    desk.ui.change('account-select-all', True)
    desk.ui.click('bulk-edit')
    desk.ui.type('bulk-password', '${PBX_PASSWORD}')
    desk.ui.click('bulk-apply')

    assert [desk.services.vault.get(a.id) for a in accounts] == ['${PBX_PASSWORD}'] * 2
    assert 'PBX_PASSWORD' in {v.name for v in desk.state.prefs.variables}
    assert desk.state.bulk.selected == ()
