"""Draggable dividers: each page's size is stored; and the screens' header."""

import json

import pytest

from sonare.desk import layout
from sonare.desk.state import DeskState


def tree(desk) -> str:
    return json.dumps(desk.ui.tree.to_json(), ensure_ascii=False)


@pytest.mark.parametrize(
    ('route', 'page'),
    [('contacts', 'contacts'), ('history', 'history'), ('messages', 'messages'), ('logs', 'logs')],
)
def test_page_starts_with_its_default_sizes(desk, route, page) -> None:
    desk.ui.navigate(route)
    assert desk.ui.find(f'panes-{page}').props['sizes'] == list(layout.PANES[page][0])


@pytest.mark.parametrize('route', ['contacts', 'history', 'messages', 'logs'])
def test_narrow_pages_stack_through_the_ardor_resizable(desk, route) -> None:
    desk.ui.navigate(route)
    assert desk.ui.find(f'panes-{route}').props['stack_below'] == '53rem'


@pytest.mark.parametrize('route', ['contacts', 'history', 'messages', 'logs'])
def test_with_nothing_chosen_the_detail_is_the_message_without_a_card(desk, route) -> None:
    desk.ui.navigate(route)
    assert desk.ui.find(f'panes-{route}').children[-1].kind == 'empty'


def test_toasts_come_up_at_the_bottom_center(desk) -> None:
    assert desk.ui.session.app.toast_position == 'bottom-center'


def test_resizing_a_divider_is_saved_and_restored_on_the_next_start(desk) -> None:
    desk.ui.navigate('contacts')
    desk.ui.change('panes-contacts', [40.0, 60.0])
    assert json.loads(desk.store.get('pane_sizes'))['contacts'] == [40.0, 60.0]
    saved = desk.store.get('pane_sizes')
    desk.ui.change('panes-contacts', [30.0, 70.0])  # the state changes, the stored one stays
    desk.store.set('pane_sizes', saved)
    desk.ui.session.submit(desk.ui.session.apply_handler, DeskState.boot).result()  # new start
    desk.ui.settle()
    assert desk.state.desk.panes['contacts'] == (40.0, 60.0)
    assert desk.state.desk.panes['logs'] == layout.PANES['logs'][0]


def test_sizes_below_the_minimum_are_not_saved(desk) -> None:
    desk.ui.navigate('contacts')
    before = desk.state.desk.panes
    desk.ui.change('panes-contacts', [5.0, 95.0])
    assert desk.state.desk.panes == before


@pytest.mark.parametrize(
    'raw',
    [
        None,
        'lixo',
        '[1, 2]',
        '{"contacts": [10, 10]}',
        '{"contacts": [5, 95]}',
        '{"contacts": [50, 50, 0]}',
        '{"contacts": ["a", "b"]}',
        '{"contacts": 7}',
        '{"contacts": [NaN, 100]}',
    ],
)
def test_invalid_saved_sizes_fall_back_to_the_defaults(raw) -> None:
    assert layout.load_panes(raw)['contacts'] == layout.PANES['contacts'][0]


def test_valid_saved_sizes_are_kept_and_other_pages_stay_default() -> None:
    loaded = layout.load_panes('{"history": [45, 55]}')
    assert loaded['history'] == (45.0, 55.0)
    assert loaded['messages'] == layout.PANES['messages'][0]


@pytest.mark.parametrize(
    ('route', 'title', 'line'),
    [
        ('logs', 'Logs', 'O que a engine e as contas disseram'),
        ('tools', 'Ferramentas', 'Testes de SIP sem fazer chamada'),
    ],
)
def test_logs_and_tools_start_with_a_page_header(desk, route, title, line) -> None:
    desk.ui.navigate(route)
    shown = tree(desk)
    assert line in shown
    assert f'"{title}"' in shown
