"""The bottom menu and the full-screen phone of a narrow window."""

from __future__ import annotations

from dataclasses import replace

from sonare.telephony.models import CallChanged
from test_desk import CALL


def shown(desk) -> bool:
    """The phone is in front of the page: in a narrow window it hides with the `aside` class."""
    return 'aside' not in str(desk.ui.find('dialer').props)


def test_bottom_menu_goes_to_the_page_and_closes_the_more_panel(desk) -> None:
    desk.ui.click('bottom-history')
    assert desk.ui.page == 'history'

    desk.ui.click('bottom-more')
    assert desk.state.desk.more
    desk.ui.click('bottom-accounts')

    assert desk.ui.page == 'accounts'
    assert not desk.state.desk.more


def test_more_panel_offers_the_profiles(desk) -> None:
    desk.ui.click('bottom-more')
    assert desk.ui.find('more-profile') is not None


def test_phone_steps_aside_on_another_page_and_comes_back(desk) -> None:
    desk.ui.click('bottom-phone')
    assert shown(desk)

    desk.ui.navigate('contacts')
    assert not shown(desk)

    desk.ui.click('bottom-phone')
    assert shown(desk)
    desk.ui.click('bottom-phone')
    assert not desk.state.desk.dialer


def test_page_of_the_menu_shows_even_when_it_is_the_current_one(desk) -> None:
    desk.ui.click('bottom-phone')
    desk.ui.click('bottom-home')
    assert not shown(desk)


def test_phone_shows_who_the_live_call_is_with_and_opens_it(desk) -> None:
    desk.emit(CallChanged(replace(CALL, state='CALLING')))
    desk.ui.navigate('home')
    desk.ui.click('bottom-phone')

    desk.ui.click('dialer-call-c1')

    assert desk.ui.page == 'history'
    assert desk.state.desk.phone_page == ''


def test_two_ringing_calls_share_one_card_group_and_both_can_be_answered(desk) -> None:
    ring = replace(CALL, incoming=True, state='INCOMING')
    desk.emit(CallChanged(ring), CallChanged(replace(ring, ref='c2')))

    assert desk.ui.find('ringing') is not None
    desk.ui.click('answer-c2')

    assert desk.engine.commands[-1][:2] == ('answer', 'c2')


def test_history_marks_the_open_call_and_the_x_goes_back_to_the_list(desk) -> None:
    desk.emit(CallChanged(replace(CALL, state='CONFIRMED', answered_at=101.0)))
    desk.ui.navigate('history')
    assert 'open' in desk.ui.find('panes-history').props['cls'].split()

    desk.ui.click('close-call')

    assert 'open' not in desk.ui.find('panes-history').props['cls'].split()
