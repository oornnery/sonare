import queue
import re
from types import SimpleNamespace

import pytest

from sonare import instance, paths
from sonare.fmt import clock, measured, party, plain
from sonare.settings import prefs, variables
from sonare.storage import Store
from sonare.telephony import convert, dialplan
from sonare.telephony import engine as engine_module
from sonare.telephony.models import Account, DialRule
from sonare.vault import Vault


@pytest.mark.parametrize(
    ('typed', 'target'),
    [
        ('(11) 4002-8922', '1140028922'),
        ('+55 11 4002.8922', '+551140028922'),
        ('tel:+5511400', '+5511400'),
        ('callto://1002', '1002'),
        ('*97', '*97'),
        ('ramal-a', 'ramala'),
        ('sip:1002@pbx.test;transport=tcp', 'sip:1002@pbx.test;transport=tcp'),
        ('1002@10.0.0.5', '1002@10.0.0.5'),
    ],
)
def test_normalize_turns_what_was_typed_into_a_dialable_target(typed: str, target: str) -> None:
    assert dialplan.normalize(typed) == target


@pytest.mark.parametrize('typed', ['', '   ', 'tel:', 'sip:a b@host', '10"02', 'a\r\nb@c'])
def test_normalize_rejects_what_cannot_be_dialed(typed: str) -> None:
    with pytest.raises(ValueError, match=r'\w'):
        dialplan.normalize(typed)


def test_account_rejects_bad_port_and_transport() -> None:
    with pytest.raises(ValueError, match='porta'):
        Account(id='a', label='A', server='s', user='u', port=0)
    with pytest.raises(ValueError, match='Transporte'):
        Account(id='a', label='A', server='s', user='u', transport='sctp')


def test_store_keeps_accounts_in_order_and_survives_reopening(tmp_path) -> None:
    path = tmp_path / 'data' / 'sonare.db'
    store = Store(path)
    first = Account(id='a', label='A', server='s', user='u')
    second = Account(id='b', label='B', server='s', user='v', register=False)
    store.save_account(first)
    store.save_account(second)
    store.save_account(Account(id='a', label='A2', server='s', user='u'))
    store.set('theme', 'dark')
    store.close()

    reopened = Store(path)
    assert [a.label for a in reopened.accounts()] == ['A2', 'B']
    assert reopened.get('theme') == 'dark'


def test_session_only_password_is_forgotten_by_a_new_vault() -> None:
    vault = Vault(persistent=False)
    assert vault.set('a', 'segredo', remember=True) is False
    assert vault.get('a') == 'segredo'
    assert Vault(persistent=False).get('a') is None


def test_formatters() -> None:
    assert clock(75) == '01:15'
    assert clock(3675) == '1:01:15'
    assert party('"Ana" <sip:1002@pbx.test;transport=tcp>') == '1002@pbx.test'
    assert measured(None) == '—'
    assert measured(0.0, ' ms') == '0,0 ms'  # in Portuguese, even outside the UI
    assert measured(1234.5) == '1.234,5'
    assert (plain(5.0, ' s'), plain(0.5, ' s')) == ('5 s', '0,5 s')
    assert measured(float('inf')) == measured(float('nan')) == '—'  # typed in a calculator


def test_second_instance_hands_its_target_to_the_first(tmp_path) -> None:
    got = queue.SimpleQueue()
    marker = tmp_path / 'instance'
    server = instance.claim(marker, '', got.put)
    assert server is not None
    try:
        assert instance.claim(marker, 'sip:1002@pbx.test', got.put) is None
        assert got.get(timeout=2) == 'sip:1002@pbx.test'
    finally:
        instance.release(server, marker)
    assert not marker.exists()


def test_stale_instance_marker_does_not_block_startup(tmp_path) -> None:
    marker = tmp_path / 'instance'
    marker.write_text('1', encoding='utf-8')
    server = instance.claim(marker, '', print)
    assert server is not None
    instance.release(server, marker)


def test_target_argument_is_taken_out_of_argv() -> None:
    argv = ['sonare', '--web', 'SIP:1002@pbx.test']
    assert instance.take_target(argv) == 'SIP:1002@pbx.test'
    assert argv == ['sonare', '--web']


# ---------------------------------------------------------------- dialing, variables, recording


def test_dialplan_first_full_match_rewrites_and_no_match_keeps_the_number() -> None:
    plan = '<00:+>x.|<0:+55>xx.|<:+5511>xxxxxxxx'
    assert dialplan.apply_dialplan(plan, '0011999') == '+11999'
    assert dialplan.apply_dialplan(plan, '011999') == '+5511999'
    assert dialplan.apply_dialplan(plan, '40028922') == '+551140028922'
    assert dialplan.apply_dialplan(plan, '*99') == '*99'
    assert dialplan.apply_dialplan('[2-9]xxx', '2345') == '2345'
    for bad, why in (('[2-', 'falta fechar o ['), ('<0+55>', 'de:para'), ('.x', "'.'")):
        with pytest.raises(ValueError, match=re.escape(why)):
            dialplan.check_plan(bad)


def test_rules_run_in_order_skip_by_prefix_and_stop() -> None:
    rules = (
        DialRule('strip_prefix', '0', starts_with=('0',)),
        DialRule('regex', r'^(\d{2})', r'($1)'),
        DialRule('add_suffix', '#', enabled=False),
        DialRule('stop'),
        DialRule('add_prefix', 'nunca'),
    )
    assert dialplan.apply_rules(rules, '011999') == '(11)999'
    assert dialplan.apply_rules(rules, '9') == '9'
    account = Account(id='a', label='A', server='s', user='u', prefix='${p}', dial_rules=rules)
    expand = lambda text: variables.expand(text, {'p': '0'})  # noqa: E731
    assert dialplan.route(account, '011999', expand) == '0(11)999'
    assert dialplan.route(account, 'sip:1@h', expand) == 'sip:1@h'  # URIs skip the rules


def test_expand_fills_variables_and_refuses_unknown_ones() -> None:
    assert variables.expand('X-${a}-${a}', {'a': '1'}) == 'X-1-1'
    assert len(variables.expand('${uuid}', {})) == 32
    with pytest.raises(ValueError, match='desconhecida'):
        variables.expand('${nada}', {})


def test_record_name_never_leaves_the_folder() -> None:
    name = prefs.record_name('{number}_{account}', number='../../etc/x', account='a b')
    assert '/' not in name
    assert not name.startswith('.')


def test_account_header_without_colon_is_refused() -> None:
    with pytest.raises(ValueError, match="Header sem ':'"):
        Account(id='a', label='A', server='s', user='u', headers=('X-Sem-Dois-Pontos',))


REGISTER_WITH_DIGEST = 'REGISTER sip:h SIP/2.0\r\nAuthorization: Digest response="abc123"\r\n\r\n'


def test_sip_trace_from_the_engine_has_no_digest_response() -> None:
    message = SimpleNamespace(
        cseq_number=1, cseq_method='REGISTER', at=1.0, direction='TX', peer='h:5060',
        transport='udp', first_line='REGISTER sip:h SIP/2.0', method='REGISTER', code=None,
        call_id='x', raw=REGISTER_WITH_DIGEST,
    )  # fmt: skip
    assert 'abc123' not in convert.sip(message).raw


def test_only_a_password_that_is_one_reference_is_replaced() -> None:
    values = {'ALFA_PASSWORD': 's3cret'}

    assert engine_module.real_password('${ALFA_PASSWORD}', values) == 's3cret'
    assert (
        engine_module.real_password('pa${ss}word', values) == 'pa${ss}word'
    )  # a real password, kept as typed
    assert engine_module.real_password(None, values) is None
    with pytest.raises(ValueError, match='ALFA2'):
        engine_module.real_password('${ALFA2}', values)


@pytest.fixture
def profile_root(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path))
    monkeypatch.setattr('sys.platform', 'linux')
    paths.active_profile.cache_clear()
    yield tmp_path / 'sonare'
    paths.active_profile.cache_clear()


def test_a_profile_has_its_own_data_folder_and_the_default_is_the_root(profile_root) -> None:
    assert paths.data_dir() == profile_root
    assert paths.profiles() == ['default']

    paths.use_profile('work')
    paths.active_profile.cache_clear()  # the next start

    assert paths.active_profile() == 'work'
    assert paths.data_dir() == profile_root / 'profiles' / 'work'
    assert paths.profiles() == ['default', 'work']


def test_the_profile_of_a_run_does_not_change_when_the_next_is_chosen(profile_root) -> None:
    assert paths.active_profile() == 'default'
    paths.use_profile('work')
    assert paths.data_dir() == profile_root  # still this run's


def test_a_profile_name_cannot_leave_the_profiles_folder(profile_root) -> None:
    for bad in ('../x', 'a/b', '', '.hidden', 'x' * 40):
        with pytest.raises(ValueError, match=r'^.{0,40}$'):
            paths.use_profile(bad)
    assert not (profile_root / 'profiles').exists()


def test_an_unknown_profile_in_the_file_falls_back_to_the_default(profile_root) -> None:
    profile_root.mkdir()
    (profile_root / 'profile').write_text('gone')
    assert paths.active_profile() == 'default'


def test_the_vault_keeps_each_profile_apart() -> None:
    plain, work = Vault(persistent=False), Vault(persistent=False, prefix='profile:work:')
    plain.set('acc', 'one', remember=False)
    assert work.get('acc') is None
