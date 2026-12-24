"""Call shortcuts, palette (Ctrl+K), menu bar, zoom, Reconnect and About."""

from importlib.metadata import version
from typing import Any

import pytest

from sonare import __version__
from sonare.accounts.handlers import AccountView
from sonare.automation.state import AutomationState
from sonare.paths import data_dir
from sonare.settings import variables
from sonare.settings.state import SettingsState
from sonare.state import Sonare
from sonare.telephony.models import (
    DIRECT,
    Account,
    CallChanged,
    CallEnded,
    CallInfo,
    CallRecord,
    EngineStarted,
)
from sonare.ui import keys
from sonare.ui.commands import CRUMB

RUNNING = EngineStarted(('PCMA/8000/1',), '0.1.25')
ANSWERED = CallInfo('c1', DIRECT, False, 'sip:1002@h', 'CONFIRMED', answered_at=5.0, call_id='x')
RINGING = CallInfo('c2', DIRECT, True, 'sip:9@h', 'INCOMING', started_at=1.0)
PLACED = CallRecord('c0', DIRECT, False, 'sip:1002@10.0.0.5', 1.0, 2.0, 9.0, 7.0, 200, 'OK')


def menu_pick(desk, menubar: int, text: str, data=None) -> None:
    """Picks item `text` of menu number `menubar` in the bar (`data`: the ✓ of a MenuCheck)."""
    desk.ui.send('menubar', f'item:{menu_item(desk, menubar, text)["i"]}', data)


def menu_item(desk, menubar: int, text: str) -> dict[str, Any]:
    items = desk.ui.find('menubar').props['menus'][menubar]['items']
    return next(item for item in items if item.get('text') == text)


def palette_texts(desk) -> list[str]:
    return [i.get('text') for i in desk.ui.find('palette').props['items']]


def palette_pick(desk, text: str) -> None:
    item = next(i for i in desk.ui.find('palette').props['items'] if i.get('text') == text)
    desk.ui.send('palette', f'item:{item["i"]}')


def sent(desk, name: str) -> list[tuple[Any, ...]]:
    return [c for c in desk.engine.commands if c[0] == name]


def put_account(desk, account: Account) -> None:
    """The account already in the screen list, as after saving in the editor."""
    desk.store.save_account(account)

    def put(state, view: AccountView) -> None:
        state.accounts = (*state.accounts, view)

    desk.ui.session.submit(
        desk.ui.session.apply_handler, put, AccountView(account, 'ready')
    ).result()
    desk.ui.settle()


def run(desk, handler, *args) -> None:
    desk.ui.session.submit(desk.ui.session.apply_handler, handler, *args).result()
    desk.ui.settle()


def start(desk, *calls: CallInfo) -> None:
    desk.emit(RUNNING)
    for call in calls:
        desk.emit(CallChanged(call))


# ---------------------------------------------------------------- call shortcuts


@pytest.mark.parametrize(
    ('combo', 'command'),
    [
        ('ctrl+e', ('hang up', 'c1', 'hangup')),
        ('ctrl+m', ('mute', 'c1', True)),
        ('ctrl+h', ('hold', 'c1', 'hold')),
    ],
)
def test_call_shortcut_acts_on_the_answered_call(desk, combo, command) -> None:
    start(desk, ANSWERED)

    desk.ui.press(combo)

    assert desk.engine.commands[-1] == command


def test_ctrl_enter_answers_the_ringing_call(desk) -> None:
    start(desk, RINGING)

    desk.ui.press('ctrl+enter')

    assert desk.engine.commands[-1] == ('answer', 'c2', 0.0)


def test_ctrl_t_asks_for_the_target_and_transfers_the_active_call(desk) -> None:
    start(desk, ANSWERED)

    desk.ui.press('ctrl+t')
    desk.ui.answer('yes', '1003')

    assert desk.engine.commands[-1] == ('transfer', 'c1', '1003')


def test_ctrl_shift_r_redials_the_last_outgoing_call(desk) -> None:
    start(desk)
    desk.emit(CallEnded(PLACED))

    desk.ui.press('ctrl+shift+r')

    assert desk.engine.commands[-1] == ('dial', DIRECT, 'sip:1002@10.0.0.5')


@pytest.mark.parametrize('combo', ['ctrl+e', 'ctrl+m', 'ctrl+h', 'ctrl+t', 'ctrl+enter'])
def test_call_shortcut_does_nothing_without_a_call(desk, combo) -> None:
    start(desk)
    before = list(desk.engine.commands)

    desk.ui.press(combo)

    assert desk.engine.commands == before
    assert desk.ui.dialogs == []


def test_answered_call_wins_over_the_ringing_one_and_enter_answers_only_the_ringing(desk) -> None:
    start(desk, RINGING, ANSWERED)

    desk.ui.press('ctrl+m')
    desk.ui.press('ctrl+enter')

    assert sent(desk, 'mute') == [('mute', 'c1', True)]
    assert sent(desk, 'answer') == [('answer', 'c2', 0.0)]


def test_ringing_call_is_the_active_one_when_nothing_is_answered(desk) -> None:
    start(desk, CallInfo('c3', DIRECT, False, 'sip:5@h', 'CALLING'), RINGING)

    desk.ui.press('ctrl+h')

    assert sent(desk, 'hold') == [('hold', 'c2', 'hold')]


# ---------------------------------------------------------------- Ctrl+F, Ctrl+N, F11


def test_ctrl_f_focuses_the_search_of_the_current_page(desk) -> None:
    desk.ui.navigate('contacts')

    desk.ui.press('ctrl+f')

    assert ['focus', 'contact-search'] in desk.ui.patches


def test_ctrl_f_does_nothing_on_a_page_without_search(desk) -> None:
    desk.ui.navigate('messages')

    desk.ui.press('ctrl+f')

    assert not [p for p in desk.ui.patches if p[0] == 'focus']


@pytest.mark.parametrize('page', sorted(keys.SEARCH))
def test_every_search_key_exists_on_its_page(desk, page) -> None:
    put_account(desk, Account('a1', 'Lab', '127.0.0.1', 'lab', kind='local'))
    desk.ui.navigate(page)
    if page == 'tools':
        desk.ui.change('tools-tabs', 'codes')  # the search belongs to the Codes tab
    if page == 'automation':  # the search only appears with scripts in the list
        run(desk, AutomationState.create_from, 'blank')
        run(desk, AutomationState.back)
    if page == 'settings':  # and here with variables in the list
        env = variables.DEFAULT_ENV
        variables.save(desk.store, variables.Variable('ramal', 'text', ((env, '1001'),)))
        run(desk, SettingsState.reload)

    assert desk.ui.find(keys.SEARCH[page]) is not None


def test_ctrl_n_opens_a_new_contact_form(desk) -> None:
    desk.ui.press('ctrl+n')

    assert desk.ui.page == 'contacts'
    assert desk.state.contacts.form.open


def test_f11_toggles_fullscreen_and_always_on_top_is_remembered(desk) -> None:
    desk.ui.press('f11')
    menu_pick(desk, 1, 'Sempre no topo', True)

    windows = [m['action'] for m in desk.ui.transport.messages if m['op'] == 'window']
    assert windows == ['fullscreen', 'on_top']
    assert desk.state.desk.on_top


# ---------------------------------------------------------------- zoom


def scale(desk) -> int:
    return int(desk.state.prefs.look.scale)


def test_zoom_keys_step_through_the_scales_and_stop_at_the_ends(desk) -> None:
    desk.ui.press('ctrl+=')
    assert scale(desk) == 110
    desk.ui.press('ctrl+=')
    desk.ui.press('ctrl+=')
    assert scale(desk) == 125
    desk.ui.press('ctrl+0')
    assert scale(desk) == 100
    desk.ui.press('ctrl+-')
    desk.ui.press('ctrl+-')
    assert scale(desk) == 90
    assert '"scale": 90' in desk.store.get('look')


def test_zoom_menu_uses_the_same_scale_as_the_appearance_panel(desk) -> None:
    menu_pick(desk, 1, 'Aumentar o zoom')

    assert scale(desk) == 110
    assert desk.state.prefs.look.mode == 'system'  # the rest of the appearance does not change


# ---------------------------------------------------------------- palette


def test_palette_offers_to_call_what_was_typed(desk) -> None:
    palette = desk.ui.find('palette')

    assert palette.props['submit_label'] == 'Ligar para {query}'
    assert 'Ligar para um número...' not in palette_texts(desk)


def test_palette_submit_dials_the_typed_number_through_the_dialer_path(desk) -> None:
    start(desk)

    desk.ui.send('palette', 'submit', '1002@10.0.0.5')

    assert desk.engine.commands[-1] == ('dial', DIRECT, '1002@10.0.0.5')


def test_palette_submit_rejects_a_blank_number_with_a_warning(desk) -> None:
    start(desk)
    before = list(desk.engine.commands)

    desk.ui.send('palette', 'submit', '  ')

    assert desk.engine.commands == before
    assert desk.ui.toasts


def test_palette_shows_call_commands_only_while_a_call_is_live(desk) -> None:
    start(desk)
    assert not {'Desligar', 'Mudo', 'Espera', 'Teclado', 'Transferir'} & set(palette_texts(desk))

    desk.emit(CallChanged(ANSWERED))
    assert {'Desligar', 'Mudo', 'Espera', 'Teclado', 'Transferir'} <= set(palette_texts(desk))
    assert 'Atender' not in palette_texts(desk)

    palette_pick(desk, 'Desligar')
    assert desk.engine.commands[-1] == ('hang up', 'c1', 'hangup')


def test_palette_keyboard_item_opens_the_dialer_on_the_keys_tab(desk) -> None:
    start(desk, ANSWERED)
    desk.ui.click('fab')
    desk.ui.change('dialer-tab', 'contacts')
    desk.ui.click('dialer-close')

    palette_pick(desk, 'Teclado')

    assert desk.state.desk.dialer
    assert desk.state.desk.dialer_tab == 'keys'


def test_palette_offers_every_page_and_settings_section(desk) -> None:
    texts = palette_texts(desk)

    assert {'Início', 'Histórico', 'Contatos', 'Mensagens', 'Contas', 'Scripts', 'Logs'} <= set(
        texts
    )
    sections = ['Áudio', 'Rede e NAT', 'Gravação', 'Geral', 'Aparência', 'Variáveis', 'Webhooks']
    assert {'Ajustes', *(f'Ajustes{CRUMB}{name}' for name in sections)} <= set(texts)


def test_palette_settings_section_opens_that_section(desk) -> None:
    palette_pick(desk, f'Ajustes{CRUMB}Rede e NAT')

    assert desk.ui.page == 'settings'
    assert desk.state.prefs.section == 'network'


def test_palette_keeps_its_groups_in_order(desk) -> None:
    labels = [i['label'] for i in desk.ui.find('palette').props['items'] if 'label' in i]

    assert labels == ['Ir para', 'Telefone', 'Ações']


# ---------------------------------------------------------------- menus


def test_call_menu_lists_call_commands_only_while_a_call_is_live(desk) -> None:
    start(desk)
    texts = [i.get('text') for i in desk.ui.find('menubar').props['menus'][2]['items']]
    assert not {'Atender', 'Desligar', 'Mudo', 'Espera', 'Teclado', 'Transferir'} & set(texts)

    desk.emit(CallChanged(ANSWERED))
    menu_pick(desk, 2, 'Mudo')
    menu_pick(desk, 2, 'Espera')
    menu_pick(desk, 2, 'Desligar')

    assert [c[0] for c in desk.engine.commands[-3:]] == ['mute', 'hold', 'hang up']


def test_call_menu_answers_the_ringing_call(desk) -> None:
    start(desk, RINGING)

    menu_pick(desk, 2, 'Atender')

    assert desk.engine.commands[-1] == ('answer', 'c2', 0.0)


def test_call_menu_modes_use_the_dialer_handlers(desk) -> None:
    start(desk)
    put_account(desk, Account('a1', 'Lab', '127.0.0.1', 'lab', kind='local'))
    desk.ui.session.submit(desk.ui.session.apply_handler, Sonare.choose_outgoing, 'a1').result()

    menu_pick(desk, 2, 'Não perturbe', True)
    assert desk.store.accounts()[0].dnd
    menu_pick(desk, 2, 'Gravar', True)
    assert desk.state.auto_record


def test_call_menu_modes_of_an_account_are_off_for_direct_calls(desk) -> None:
    assert menu_item(desk, 2, 'Não perturbe').get('disabled')
    assert menu_item(desk, 2, 'Atender automático').get('disabled')


def test_file_menu_creates_a_contact_and_a_script(desk) -> None:
    menu_pick(desk, 0, 'Novo contato')
    assert desk.ui.page == 'contacts'
    assert desk.state.contacts.form.open

    menu_pick(desk, 0, 'Novo script')
    assert desk.ui.page == 'automation'
    assert desk.state.automation.dialog == 'new'


def test_file_menu_import_contacts_asks_for_a_file(desk) -> None:
    desk.ui.transport.file_answers.append(None)

    menu_pick(desk, 0, 'Importar contatos')

    assert desk.ui.page == 'contacts'


def test_reconnect_restarts_the_engine_with_the_same_config(desk) -> None:
    start(desk)
    config = desk.state.prefs.saved.engine()

    menu_pick(desk, 0, 'Reconectar contas')

    assert sent(desk, 'reconnect') == [('reconnect', config, ())]


def test_reconnect_with_a_call_asks_before_hanging_everything_up(desk) -> None:
    start(desk, ANSWERED)

    menu_pick(desk, 0, 'Reconectar contas')
    assert not sent(desk, 'reconnect')

    desk.ui.answer('yes')
    assert len(sent(desk, 'reconnect')) == 1


# ---------------------------------------------------------------- About and Shortcuts


def test_about_shows_the_versions_python_system_and_data_folder(desk) -> None:
    menu_pick(desk, 3, 'Sobre o Sonare')

    assert desk.state.desk.about
    rows = dict(desk.ui.find('about-rows').props['items'])
    assert rows['Sonare'] == __version__
    assert rows['simple-phone'] == version('simple-phone')
    assert {'Python', 'Sistema', 'Pasta de dados'} <= set(rows)


def registered(desk) -> set[str]:
    return set(desk.ui.session.app.keys)


def shown_combos(shown: str) -> set[str]:
    """The keys a dialog row promises: `Ctrl+Shift+R`, `Ctrl+1…9`."""
    if '…' in shown:
        first, last = shown.split('+')[1].split('…')
        return {f'ctrl+{n}' for n in range(int(first), int(last) + 1)}
    return {shown.lower()}


def test_shortcuts_dialog_lists_exactly_the_registered_keys(desk) -> None:
    rows = [row for group in keys.shortcuts().values() for row in group]
    promised = set().union(*(shown_combos(shown) for shown, _ in rows if shown in keys_shown()))

    assert promised == registered(desk)
    assert registered(desk) == set(keys.REGISTERED)


def keys_shown() -> set[str]:
    """Rows with a handler: Esc, Enter and Ctrl+K belong to the browser and are not registered."""
    return {key.shown for key in keys.KEYS.values() if key.handlers}


def test_shortcuts_dialog_shows_the_table(desk) -> None:
    desk.ui.press('ctrl+/')

    groups = desk.ui.find('shortcuts').props['groups']
    rows = [tuple(row) for group in groups for row in group['keys']]
    assert rows == [(key.shown, key.text) for key in keys.KEYS.values()]


def test_every_menu_hint_is_a_listed_shortcut(desk) -> None:
    listed = {key.shown for key in keys.KEYS.values()}
    for menu in desk.ui.find('menubar').props['menus']:
        for item in menu['items']:
            if item.get('shortcut'):
                assert item['shortcut'] in listed


def test_menu_and_palette_items_have_stable_keys(desk) -> None:
    assert menu_item(desk, 0, 'Nova conta')['i'] == '0:new-account'
    assert menu_item(desk, 1, 'Aumentar o zoom')['i'] == '1:zoom-in'
    assert menu_item(desk, 3, 'Atalhos')['i'] == '3:shortcuts'
    palette = {i.get('text'): i['i'] for i in desk.ui.find('palette').props['items'] if 'text' in i}
    assert palette['Nova conta'] == 'new-account'
    assert palette['Sair'] == 'quit'

    menu_pick(desk, 3, 'Sobre o Sonare')
    assert desk.state.desk.about


def test_about_opens_the_data_folder_with_the_system(desk) -> None:
    menu_pick(desk, 3, 'Sobre o Sonare')

    desk.ui.click('about-data')

    assert desk.ui.opened == [('open', str(data_dir().resolve()))]
