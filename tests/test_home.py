"""Home: recents with names, outgoing account, Customize and search."""

import json
from dataclasses import replace

import pytest
from ardor.testing import iter_nodes

from sonare.desk import layout
from sonare.desk.state import DeskState
from sonare.telephony.models import CallEnded, CallRecord, EngineStarted

RECORD = CallRecord(
    'r1', 'direct', False, 'sip:1001@pbx.test', 100.0, 101.0, 131.0, 30.0, 200, 'OK', call_id='d1'
)


def add_account(desk, user: str, label: str = '') -> None:
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.type('f-server', 'pbx.test')
    desk.ui.type('f-user', user)
    if label:
        desk.ui.type('f-label', label)
    desk.ui.click('f-save')
    desk.ui.navigate('home')


def test_recent_call_shows_the_contact_name_when_the_number_matches(desk) -> None:
    desk.ui.navigate('contacts')
    desk.ui.click('new-contact')
    desk.ui.type('c-name', 'Diego Alves')
    desk.ui.type('c-number-0', '1001')
    desk.ui.click('c-save')
    desk.emit(CallEnded(RECORD))
    desk.ui.navigate('home')
    keyed = [n for n in iter_nodes(desk.ui.tree) if str(n.key).startswith('recent-')]
    assert 'Diego Alves' in [n.props.get('text') for row in keyed for n in iter_nodes(row)]


def test_the_contact_button_calls_the_contact_and_not_the_last_number(desk) -> None:
    desk.ui.navigate('contacts')
    desk.ui.click('new-contact')
    desk.ui.type('c-name', 'Diego Alves')
    desk.ui.type('c-number-0', '1007@pbx.test')
    desk.ui.click('c-save')
    desk.emit(EngineStarted(('PCMA/8000/1',), '0.1.38'), CallEnded(RECORD))
    desk.ui.navigate('home')
    desk.ui.click(f'home-call-{desk.state.contacts.items[0].id}')
    dialed = [c[2] for c in desk.engine.commands if c[0] == 'dial']
    assert len(dialed) == 1
    assert '1007@pbx.test' in dialed[0]


def test_recent_call_without_contact_keeps_the_number(desk) -> None:
    desk.emit(CallEnded(replace(RECORD, remote='sip:1009@pbx.test')))
    desk.ui.navigate('home')
    assert '1009@pbx.test' in desk.ui.texts()


def test_ctrl_number_chooses_the_nth_account_as_outgoing(desk) -> None:
    add_account(desk, '1001')
    add_account(desk, '1002')
    desk.emit(EngineStarted(('PCMA/8000/1',), '0.1.25'))
    second = desk.state.accounts[1].account
    desk.ui.press('ctrl+2')
    assert desk.state.outgoing == second.id


def test_ctrl_number_beyond_the_list_changes_nothing(desk) -> None:
    before = desk.state.outgoing
    desk.ui.press('ctrl+9')
    assert desk.state.outgoing == before


def test_customize_hides_a_card_and_done_keeps_it_across_restarts(desk) -> None:
    desk.ui.click('Personalizar')
    desk.ui.click('home-hide-recent')
    desk.ui.click('home-done')
    assert not desk.state.desk.home_editing
    saved = layout.load(desk.store.get('home_layout'))
    assert saved[0] == ('today', 'rates', 'codes', 'mos_day', 'pinned')
    desk.ui.click('Personalizar')
    desk.ui.click('home-hide-today')
    desk.ui.click('home-discard')
    assert desk.state.desk.home_cols == saved


def test_add_menu_only_appears_when_a_card_is_hidden(desk) -> None:
    desk.ui.click('Personalizar')
    assert desk.ui.find('home-add') is not None  # the two MOS cards outside the default
    for card in ('mos_account', 'mos_target'):
        desk.ui.session.submit(desk.ui.session.apply_handler, DeskState.add_card, card).result()
    desk.ui.settle()
    with pytest.raises(LookupError):
        desk.ui.find('home-add')


def test_discard_throws_the_draft_away(desk) -> None:
    desk.ui.click('Personalizar')
    desk.ui.click('home-hide-today')
    desk.ui.click('home-discard')
    assert desk.state.desk.home_cols == layout.DEFAULT
    assert not desk.state.desk.home_editing


def test_restore_default_brings_back_the_original_layout(desk) -> None:
    desk.ui.click('Personalizar')
    desk.ui.click('home-hide-today')
    desk.ui.click('home-reset')
    assert desk.state.desk.home_cols == layout.DEFAULT


def test_dropping_a_card_keeps_the_new_order_only_with_the_same_cards(desk) -> None:
    desk.ui.click('Personalizar')
    left, right = layout.DEFAULT
    moved = [[*left[1:], right[0]], [left[0], *right[1:]]]
    drop = lambda raw: desk.ui.session.submit(  # noqa: E731
        desk.ui.session.apply_handler, DeskState.arrange, raw
    ).result()
    drop(json.dumps(moved))
    desk.ui.settle()
    assert desk.state.desk.home_cols == (tuple(moved[0]), tuple(moved[1]))

    drop(json.dumps([['today'], []]))  # would drop cards: ignored
    drop('not json')
    desk.ui.settle()
    assert desk.state.desk.home_cols == (tuple(moved[0]), tuple(moved[1]))


def test_hidden_card_comes_back_through_the_shorter_column() -> None:
    cols = layout.hide(layout.DEFAULT, 'contacts')
    assert layout.hidden(cols) == ('contacts', 'mos_account', 'mos_target')
    assert layout.add(cols, 'contacts') == layout.DEFAULT
    assert layout.add(layout.DEFAULT, 'today') == layout.DEFAULT


def test_corrupt_saved_layout_falls_back_to_the_default() -> None:
    assert layout.load('lixo') == layout.DEFAULT
    assert layout.load('[["today", "today"], []]') == layout.DEFAULT
    assert layout.load('[["nada"], []]') == layout.DEFAULT


def test_ctrl_slash_opens_the_shortcuts_dialog(desk) -> None:
    desk.ui.press('ctrl+/')
    assert desk.state.desk.shortcuts
