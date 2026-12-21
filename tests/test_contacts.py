"""Contacts, BLF, presence and SIP messages: the parsers and the UI over the fake engine."""

import sqlite3
import time

import pytest

from sonare.contacts import csvfile, formats, store, vcard
from sonare.contacts.store import Contact, Message, number_key, peer_key
from sonare.telephony.models import (
    DIRECT,
    CommandFailed,
    EngineStarted,
    MessageReceived,
    MwiChanged,
    PresenceChanged,
    RequestResult,
)

RUNNING = EngineStarted(('PCMA/8000/1',), '0.1.25')


def add_account(desk):
    desk.ui.navigate('accounts')
    desk.ui.click('Nova conta')
    desk.ui.type('f-server', 'pbx.test')
    desk.ui.type('f-user', '1001')
    desk.ui.click('f-save')
    return desk.state.accounts[-1].account


def add_contact(desk, name, *numbers, account='', monitor='', notes=''):
    """Creates through the form; each number is 'number' or ('label', 'number')."""
    desk.ui.navigate('contacts')
    desk.ui.click('new-contact')
    desk.ui.type('c-name', name)
    for i, item in enumerate(numbers):
        label, number = item if isinstance(item, tuple) else ('', item)
        if i:
            desk.ui.click('c-add')
        if label:
            desk.ui.type(f'c-label-{i}', label)
        desk.ui.type(f'c-number-{i}', number)
    if account:
        desk.ui.change('c-account', account)
    if monitor:
        desk.ui.change('c-monitor', monitor)
    if notes:
        desk.ui.type('c-notes', notes)
    desk.ui.click('c-save')


def open_contact(desk, name):
    contact = next(c for c in desk.state.contacts.items if c.name == name)
    desk.ui.navigate('contacts')
    desk.ui.click(f'contact-{contact.id}')
    return contact


def menu(desk, key, text):
    """Picks item `text` of menu `key`."""
    items = desk.ui.find(key).props['items']
    index = next(i for i, item in enumerate(items) if item.get('text') == text)
    desk.ui.send(key, f'item:{index}')


def pick_file(desk, key, answer):
    """Clicks `key` and answers the file dialog with `answer`."""
    desk.ui.transport.file_answers.append(answer)
    desk.ui.click(key)
    # Ardor's Tester releases the dialog task a moment before queueing the response
    time.sleep(0.05)
    desk.ui.settle()


def sent(desk):
    return [c for c in desk.engine.commands if c[0] == 'send message']


# ---------------------------------------------------------------- unit: addresses and files


def test_number_key_ignores_display_name_scheme_params_and_punctuation() -> None:
    assert number_key('"Ana" <sip:11 4002-8922@PBX.test>;tag=1') == '1140028922@pbx.test'
    assert number_key('(11) 4002-8922') == '1140028922'
    assert peer_key('1002', 'pbx.test') == '1002@pbx.test'
    assert peer_key('ana@other', 'pbx.test') == 'ana@other'


def test_csv_with_semicolons_reads_several_numbers_and_counts_invalid_rows() -> None:
    text = (
        'Nome;Telefone;Celular;Empresa;E-mail;Tags;Favorito\n'
        'Ana;(11) 4002-8922 | sip:ana@pbx.test;11 98888-7777;ACME;ana@acme.com;cliente, vip;sim\n'
        'Sem número;;;ACME;;;\n'
        'Bia;1003;;;email-ruim;;\n'
        ';;;;;;\n'
    )
    found, invalid = csvfile.parse(text)

    assert invalid == 2
    (ana,) = found
    assert ana.numbers == ('1140028922', 'sip:ana@pbx.test', '11988887777')
    assert ana.labels == ('', '', 'celular')
    assert (ana.company, ana.email, ana.tags, ana.favorite) == (
        'ACME',
        'ana@acme.com',
        ('cliente', 'vip'),
        True,
    )


def test_csv_without_a_number_column_is_refused() -> None:
    with pytest.raises(ValueError, match='coluna de número'):
        csvfile.parse('nome,empresa\nAna,ACME\n')


def test_google_csv_joins_name_parts_keeps_phone_labels_and_groups() -> None:
    text = (
        'Name,Given Name,Family Name,Group Membership,E-mail 1 - Type,E-mail 1 - Value,'
        'Phone 1 - Type,Phone 1 - Value,Phone 2 - Label,Phone 2 - Value,Organization 1 - Name,'
        'Organization 1 - Title\n'
        ',Ana,Ribeiro,* myContacts ::: Suporte,* Work,ana@acme.com,* Mobile,'
        '+55 11 94002-8922 ::: 1002,Work,1003,ACME,Analista\n'
    )
    (ana,), invalid = csvfile.parse(text)

    assert invalid == 0
    assert ana.name == 'Ana Ribeiro'
    assert ana.numbers == ('+5511940028922', '1002', '1003')
    assert ana.labels == ('celular', 'celular', 'trabalho')
    assert (ana.email, ana.company, ana.tags) == ('ana@acme.com', 'ACME', ('Suporte',))


def test_outlook_csv_labels_each_phone_column_and_skips_fax() -> None:
    text = (
        'Title,First Name,Middle Name,Last Name,Company,Business Phone,Business Fax,Mobile Phone,'
        'Home Phone,E-mail Address,Notes,Categories\n'
        ',Carla,,Mendes,X,+55 21 3333-4444,555,+55 21 99999-0000,,carla@x.com,obs,Clientes;VIP\n'
    )
    (carla,), _ = csvfile.parse(text)

    assert carla.name == 'Carla Mendes'
    assert carla.numbers == ('+552133334444', '+5521999990000')
    assert carla.labels == ('trabalho', 'celular')
    assert (carla.notes, carla.tags) == ('obs', ('Clientes', 'VIP'))


def test_vcard_3_unfolds_unescapes_and_falls_back_to_n() -> None:
    text = (
        'BEGIN:VCARD\r\nVERSION:3.0\r\nN:Souza;Ana;;;\r\nitem1.TEL;TYPE=CELL:+55 11 4002\r\n'
        ' -8922\r\nIMPP:sip:ana@pbx.test\r\nORG:ACME\\, Ltda;TI\r\nNOTE:linha 1\\nlinha 2\r\n'
        'CATEGORIES:cliente,vip\r\nEND:VCARD\r\nBEGIN:VCARD\r\nFN:Sem número\r\nEND:VCARD\r\n'
    )
    found, invalid = vcard.parse(text)

    assert invalid == 1
    (ana,) = found
    assert ana.name == 'Ana Souza'
    assert ana.numbers == ('+551140028922', 'sip:ana@pbx.test')
    assert ana.labels == ('celular', 'SIP')
    assert (ana.company, ana.notes, ana.tags) == (
        'ACME, Ltda',
        'linha 1\nlinha 2',
        ('cliente', 'vip'),
    )


def test_vcard_2_1_reads_bare_types_and_quoted_printable() -> None:
    text = (
        'BEGIN:VCARD\r\nVERSION:2.1\r\nFN;CHARSET=UTF-8;ENCODING=QUOTED-PRINTABLE:Jo=C3=A3o=\r\n'
        ' Silva\r\nTEL;CELL;VOICE:+5511988887777\r\nTEL;WORK:1005\r\nEND:VCARD\r\n'
    )
    (joao,), _ = vcard.parse(text)

    assert joao.name == 'João Silva'
    assert joao.numbers == ('+5511988887777', '1005')
    assert joao.labels == ('celular', 'trabalho')


def test_vcard_4_reads_tel_uris_and_free_labels() -> None:
    text = (
        'BEGIN:VCARD\nVERSION:4.0\nFN:Diego Alves\n'
        'TEL;VALUE=uri;TYPE="home,voice":tel:+1-555-555-5555;ext=55\n'
        'item1.TEL:1001\nitem1.X-ABLabel:ramal\nEND:VCARD\n'
    )
    (diego,), _ = vcard.parse(text)

    assert diego.numbers == ('+15555555555', '1001')
    assert diego.labels == ('casa', 'ramal')


def test_vcard_export_reads_back_the_same_contacts_and_labels() -> None:
    contact = formats.clean(
        'José; da Silva, Jr. ' + 'x' * 80,
        [('celular', '1002'), ('', 'jose@pbx.test'), ('ramal', '2001')],
        company='ACME',
        email='jose@acme.com',
        notes='a\nb',
        tags=['vip'],
        favorite=True,
    )
    text = vcard.dump([contact])

    assert all(len(line.encode()) <= vcard.VCARD_LINE for line in text.split('\r\n'))
    (back,), invalid = vcard.parse(text)
    assert invalid == 0
    assert back.name == contact.name
    assert back.numbers == ('1002', 'sip:jose@pbx.test', '2001')
    assert back.labels == ('celular', 'SIP', 'ramal')
    assert (back.email, back.notes, back.tags, back.favorite) == (
        'jose@acme.com',
        'a\nb',
        ('vip',),
        True,
    )


def test_read_text_refuses_big_binary_and_accepts_windows_1252(tmp_path) -> None:
    big, binary, latin = tmp_path / 'big.csv', tmp_path / 'bin.csv', tmp_path / 'latin.csv'
    big.write_bytes(b'a' * (formats.MAX_BYTES + 1))
    binary.write_bytes(b'nome\x00numero')
    latin.write_bytes('nome,número\nJoão,1002\n'.encode('cp1252'))

    with pytest.raises(ValueError, match='grande demais'):
        formats.read_text(big)
    with pytest.raises(ValueError, match='texto'):
        formats.read_text(binary)
    assert formats.read_text(latin).startswith('nome,número')


def test_stored_messages_are_capped_per_peer_and_in_total(monkeypatch) -> None:
    db = sqlite3.connect(':memory:')
    store.create(db)
    monkeypatch.setattr(store, 'MAX_PER_PEER', 3)
    monkeypatch.setattr(store, 'MAX_STORED', 5)
    for i in range(5):
        store.add_message(db, Message(0, 'a@x', DIRECT, False, f'a{i}', float(i), 'received'))
    assert [m.body for m in store.thread(db, 'a@x')] == ['a2', 'a3', 'a4']

    for i in range(4):
        store.add_message(db, Message(0, f'p{i}@x', DIRECT, False, 'oi', 10.0 + i, 'received'))

    assert db.execute('SELECT COUNT(*) FROM messages').fetchone()[0] == 5
    assert [m.body for m in store.thread(db, 'a@x')] == ['a4']  # the oldest ones left


# ---------------------------------------------------------------- the address book


def test_saved_contact_is_found_by_number_and_a_duplicate_number_is_refused(desk) -> None:
    add_contact(desk, 'Ana', '(11) 4002-8922', 'sip:ana@pbx.test')
    add_contact(desk, 'Outra Ana', '11 4002 8922')

    assert desk.state.contacts.form.error == 'Número já cadastrado em Ana'
    assert [c.name for c in desk.state.contacts.items] == ['Ana']
    desk.ui.click('Cancelar')
    desk.ui.type('contact-search', '4002-8922')
    assert 'Ana' in desk.ui.texts()
    assert '1 de 1 contato' in desk.ui.texts()
    desk.ui.type('contact-search', 'ninguém')
    assert desk.ui.find('Nenhum contato com esse texto')


def test_list_is_grouped_by_initial_and_shows_extra_numbers(desk) -> None:
    add_contact(desk, 'Bruno', '1003', '1004')
    add_contact(desk, 'Ana', '1002')
    texts = desk.ui.texts()

    assert texts.index('A') < texts.index('Ana') < texts.index('B') < texts.index('Bruno')
    assert '1003  +1' in texts


def test_new_contact_opens_with_its_details(desk) -> None:
    add_contact(
        desk, 'Ana', ('ramal', '1002'), ('celular', '11 98888-7777'), notes='Suporte nível 2'
    )

    texts = desk.ui.texts()
    assert desk.state.contacts.selected == desk.state.contacts.items[0].id
    assert [t for t in texts if t in ('ramal', '1002', 'celular', '11988887777')] == [
        'ramal',
        '1002',
        'celular',
        '11988887777',
    ]
    assert 'Padrão (Direto (IP ou URI))' in texts
    assert texts[texts.index('BLF') + 1] == 'desligada'
    assert 'Suporte nível 2' in texts


def test_favorite_filter_shows_only_starred_contacts(desk) -> None:
    add_contact(desk, 'Ana', '1002')
    add_contact(desk, 'Bia', '1003')
    open_contact(desk, 'Bia')
    menu(desk, 'detail-more', 'Favoritar')
    desk.ui.change('only-favorites', True)

    texts = desk.ui.texts()
    assert 'Bia' in texts
    assert 'Ana' not in texts


def test_contact_without_number_shows_the_error_and_saves_nothing(desk) -> None:
    add_contact(desk, 'Ana', '')

    assert desk.state.contacts.form.error == 'Informe ao menos um número ou URI SIP'
    assert desk.state.contacts.items == ()


def test_removed_number_row_is_not_saved(desk) -> None:
    desk.ui.navigate('contacts')
    desk.ui.click('new-contact')
    desk.ui.type('c-name', 'Ana')
    desk.ui.type('c-number-0', '1002')
    desk.ui.click('c-add')
    desk.ui.type('c-number-1', '1003')
    desk.ui.click('c-drop-0')
    desk.ui.click('c-save')

    assert desk.state.contacts.items[0].numbers == ('1003',)


def test_number_button_dials_by_the_preferred_account(desk) -> None:
    account = add_account(desk)
    add_contact(desk, 'Ana', '1002', account=account.id)
    contact = open_contact(desk, 'Ana')

    desk.ui.click(f'call-{contact.id}-0')

    assert desk.engine.commands[-1] == ('dial', account.id, '1002')


def test_dialing_a_bare_number_without_an_account_becomes_a_toast(desk) -> None:
    add_contact(desk, 'Ana', '1002')
    desk.ui.click('detail-call')

    assert desk.ui.toasts[-1].startswith('Sem conta escolhida')


def test_deleting_a_contact_asks_first(desk) -> None:
    add_contact(desk, 'Ana', '1002')
    menu(desk, 'detail-more', 'Apagar')
    assert desk.state.contacts.items != ()

    desk.ui.answer('yes')

    assert desk.state.contacts.items == ()
    assert desk.ui.find('Escolha um contato')


def test_duplicate_opens_a_copy_without_numbers(desk) -> None:
    add_contact(desk, 'Ana', ('ramal', '1002'), notes='nível 2')
    menu(desk, 'detail-more', 'Duplicar')

    form = desk.state.contacts.form
    assert (form.open, form.id, form.name.value, form.notes.value) == (
        True,
        0,
        'Ana (cópia)',
        'nível 2',
    )
    assert [(r.label, r.number) for r in form.rows] == [('ramal', '')]


def test_copy_as_text_puts_name_and_numbers_in_the_clipboard(desk) -> None:
    add_contact(desk, 'Ana', ('ramal', '1002'))
    menu(desk, 'detail-more', 'Copiar como texto')

    assert ['copy', 'Ana\nramal: 1002'] in desk.ui.patches


def test_calls_tab_lists_history_with_the_contact(desk) -> None:
    from sonare.telephony.models import CallEnded, CallRecord

    desk.emit(
        CallEnded(
            CallRecord('r1', DIRECT, False, 'sip:1002@pbx.test', 1.0, 2.0, 70.0, 68.0, 200, 'OK')
        ),
        CallEnded(
            CallRecord('r2', DIRECT, False, 'sip:1009@pbx.test', 1.0, None, 5.0, 0.0, 486, 'Busy')
        ),
    )
    add_contact(desk, 'Ana', '1002')
    desk.ui.change('contact-tabs', 'calls')

    texts = desk.ui.texts()
    assert '1002@pbx.test' in texts
    assert '1009@pbx.test' not in texts
    assert '1:08' in texts


def test_import_of_a_binary_file_is_refused(desk, tmp_path) -> None:
    path = tmp_path / 'contatos.csv'
    path.write_bytes(b'\x00\x01\x02')
    desk.ui.navigate('contacts')
    pick_file(desk, 'import', (str(path),))

    assert desk.ui.toasts[-1] == 'Não foi possível importar'
    assert desk.state.contacts.items == ()


def test_import_skips_duplicates_and_invalid_rows_and_says_how_many(desk, tmp_path) -> None:
    add_contact(desk, 'Ana', '1002')
    path = tmp_path / 'contatos.csv'
    path.write_text('nome,numero\nAna de novo,1002\nBia,1003\nBia 2,1003\nRuim,\n', 'utf-8')
    pick_file(desk, 'import', (str(path),))

    assert [c.name for c in desk.state.contacts.items] == ['Ana', 'Bia']
    toast = next(p[1] for p in reversed(desk.ui.patches) if p[0] == 'toast')
    assert toast['text'] == '1 contatos importados'
    assert toast['description'] == '3 ignorados: 2 duplicados, 1 inválidos'


def test_export_writes_a_vcard_file(desk, tmp_path) -> None:
    add_contact(desk, 'Ana', ('ramal', '1002'))
    path = tmp_path / 'saida.vcf'
    pick_file(desk, 'export', str(path))

    (back,), _ = vcard.parse(path.read_text('utf-8'))
    assert (back.name, back.numbers, back.labels) == ('Ana', ('1002',), ('ramal',))


# ---------------------------------------------------------------- BLF, presence and voicemail


def test_blf_subscribes_the_dialog_state_and_shows_the_line_state(desk) -> None:
    account = add_account(desk)
    add_contact(desk, 'Ana', '1002', account=account.id, monitor='blf')
    desk.emit(RUNNING)

    assert ('subscribe', account.id, '1002@pbx.test', True) in desk.engine.commands
    assert 'sem estado' in desk.ui.texts()

    desk.emit(PresenceChanged(account.id, 'sip:1002@pbx.test', 'available', ''))
    assert 'livre' in desk.ui.texts()
    assert desk.ui.find('watched')  # the Watched card

    desk.emit(PresenceChanged(account.id, 'sip:1002@pbx.test', 'busy', 'early'))
    assert 'tocando' in desk.ui.texts()
    desk.emit(PresenceChanged(account.id, 'sip:1002@pbx.test', 'busy', 'confirmed'))
    assert 'em chamada' in desk.ui.texts()


def test_switching_from_presence_to_blf_subscribes_again(desk) -> None:
    account = add_account(desk)
    add_contact(desk, 'Ana', '1002', account=account.id, monitor='presence')
    desk.emit(RUNNING)
    desk.ui.click('detail-edit')
    desk.ui.change('c-monitor', 'blf')
    desk.ui.click('c-save')

    watch = [c for c in desk.engine.commands if c[0] in ('subscribe', 'unsubscribe')]
    assert watch == [
        ('subscribe', account.id, '1002@pbx.test', False),
        ('unsubscribe', account.id, '1002@pbx.test'),
        ('subscribe', account.id, '1002@pbx.test', True),
    ]


def test_presence_is_unknown_until_the_first_event_and_moves_only_its_contact(desk) -> None:
    account = add_account(desk)
    add_contact(desk, 'Ana', '1002', account=account.id, monitor='presence')
    add_contact(desk, 'Bia', 'bia@other.test', account=account.id, monitor='presence')
    assert not [c for c in desk.engine.commands if c[0] == 'subscribe']  # the engine is not up yet

    desk.emit(RUNNING)
    assert [c for c in desk.engine.commands if c[0] == 'subscribe'] == [
        ('subscribe', account.id, '1002@pbx.test', False),
        ('subscribe', account.id, 'bia@other.test', False),
    ]
    assert {p.status for p in desk.state.contacts.presence} == {'unknown'}

    desk.emit(PresenceChanged(account.id, 'sip:1002@pbx.test', 'busy', 'Em reunião'))

    statuses = {p.key: p.status for p in desk.state.contacts.presence}
    assert statuses == {'1002@pbx.test': 'busy', 'bia@other.test': 'unknown'}
    open_contact(desk, 'Ana')
    assert 'Ocupado · Em reunião' in desk.ui.texts()


def test_waiting_voicemail_shows_on_the_contacts_page(desk) -> None:
    account = add_account(desk)
    desk.ui.navigate('contacts')
    desk.emit(MwiChanged(account.id, True, 'Voice-Message: 2/5'))

    assert desk.ui.find(f'Correio de voz em {account.label}').props['text'] == 'Voice-Message: 2/5'


# ---------------------------------------------------------------- messages inside the contact


def test_sent_message_becomes_delivered_or_failed_by_the_request_result(desk) -> None:
    account = add_account(desk)
    add_contact(desk, 'Ana', '1002', account=account.id)
    desk.ui.change('contact-tabs', 'chat')
    desk.ui.send('composer', 'submit', 'Oi')
    desk.ui.send('composer', 'submit', 'Tudo bem?')

    first, second = sent(desk)
    assert first[:5] == ('send message', account.id, 'MESSAGE', '1002@pbx.test', 'Oi')
    assert first[5] != second[5]
    assert [m.status for m in desk.state.messages.thread] == ['sending', 'sending']

    desk.emit(
        RequestResult(first[5], 'MESSAGE', 'sip:1002@pbx.test', 200, 'OK', 12.0),
        RequestResult(second[5], 'MESSAGE', 'sip:1002@pbx.test', None, 'Sem resposta', None),
    )

    thread = desk.state.messages.thread
    assert [(m.status, m.code, m.reason) for m in thread] == [
        ('delivered', 200, 'OK'),
        ('failed', None, 'Sem resposta'),
    ]
    assert desk.ui.toasts[-1] == 'Mensagem não entregue'


def test_message_button_of_a_number_opens_the_chat_with_it(desk) -> None:
    account = add_account(desk)
    add_contact(desk, 'Ana', '1002', '1003', account=account.id)
    desk.ui.click('message-1')

    assert desk.state.contacts.tab == 'chat'
    assert (desk.state.messages.current, desk.state.messages.account) == (
        '1003@pbx.test',
        account.id,
    )
    assert desk.ui.find('composer')


def test_bare_number_without_an_account_has_no_chat(desk) -> None:
    add_contact(desk, 'Ana', '1002')
    desk.ui.change('contact-tabs', 'chat')

    assert desk.ui.find('chat-no-host')
    assert not desk.state.messages.viewing


def test_message_that_could_not_be_sent_fails_instead_of_sending_forever(desk) -> None:
    add_contact(desk, 'Ana', 'ana@10.0.0.5')
    desk.ui.change('contact-tabs', 'chat')
    desk.ui.send('composer', 'submit', 'Oi')
    desk.emit(CommandFailed('send message', 'Conta indisponível'))

    (message,) = desk.state.messages.thread
    assert (message.account_id, message.status, message.reason) == (
        DIRECT,
        'failed',
        'Conta indisponível',
    )


def test_received_message_from_outside_the_book_is_listed_with_unread_count(desk) -> None:
    desk.ui.navigate('contacts')
    desk.emit(
        MessageReceived('a', '"Ana" <sip:ana@pbx.test>;tag=9', 'Oi', 100.0),
        MessageReceived('a', 'sip:ana@pbx.test', 'Está aí?', 101.0),
    )

    (conversation,) = desk.state.messages.conversations
    assert (conversation.peer, conversation.unread, conversation.last) == (
        'ana@pbx.test',
        2,
        'Está aí?',
    )
    assert desk.ui.toasts[-1] == 'Mensagem de ana@pbx.test'
    assert desk.ui.find('unread-ana@pbx.test').props['text'] == '2'

    desk.ui.click('stranger-ana@pbx.test')
    assert desk.state.messages.conversations[0].unread == 0
    assert [m.body for m in desk.state.messages.thread] == ['Oi', 'Está aí?']


def test_message_to_the_open_chat_is_read_and_others_count_on_the_contact(desk) -> None:
    add_contact(desk, 'Ana', 'ana@10.0.0.5')
    add_contact(desk, 'Bia', 'bia@10.0.0.5')
    desk.ui.change('contact-tabs', 'chat')  # Bia, the last one created, is open
    desk.emit(
        MessageReceived(DIRECT, 'sip:bia@10.0.0.5', 'lido', 1.0),
        MessageReceived(DIRECT, 'sip:ana@10.0.0.5', 'não lido', 2.0),
    )

    ana = next(c for c in desk.state.contacts.items if c.name == 'Ana')
    assert desk.ui.find(f'unread-{ana.id}').props['text'] == '1'
    assert desk.ui.toasts[-1] == 'Mensagem de Ana'
    assert [m.body for m in desk.state.messages.thread] == ['lido']


def test_a_burst_of_messages_gives_one_warning_instead_of_a_toast_each(desk) -> None:
    desk.emit(*(MessageReceived('a', f'sip:spam{i}@evil.test', 'x', float(i)) for i in range(20)))

    toasts = desk.ui.toasts
    assert toasts.count('Muitas mensagens chegando') == 1
    assert len([t for t in toasts if t.startswith('Mensagem de')]) == 3
    assert len(desk.state.messages.conversations) == 20


def test_deleting_a_conversation_asks_first(desk) -> None:
    desk.emit(MessageReceived('a', 'sip:ana@pbx.test', 'Oi', 100.0))
    desk.ui.navigate('contacts')
    desk.ui.click('stranger-ana@pbx.test')
    menu(desk, 'detail-more', 'Apagar a conversa')
    desk.ui.answer('yes')

    assert desk.state.messages.conversations == ()


def test_contacts_of_an_older_database_gain_labels_and_blf() -> None:
    db = sqlite3.connect(':memory:')
    db.execute(
        'CREATE TABLE contacts (id INTEGER PRIMARY KEY, name TEXT NOT NULL, numbers TEXT NOT NULL, '
        'company TEXT NOT NULL, email TEXT NOT NULL, notes TEXT NOT NULL, tags TEXT NOT NULL, '
        'favorite INTEGER NOT NULL, account TEXT NOT NULL, watch INTEGER NOT NULL)'
    )
    db.execute("INSERT INTO contacts VALUES (1, 'Ana', '[\"1002\"]', '', '', '', '[]', 0, '', 0)")
    store.create(db)
    store.save_contact(db, Contact(0, 'Bia', ('1003',), labels=('ramal',), blf=True))

    ana, bia = store.contacts(db)
    assert (ana.labels, ana.blf, ana.label(0)) == ((), False, 'número')
    assert (bia.labels, bia.blf, bia.label(0)) == (('ramal',), True, 'ramal')


def test_back_button_closes_the_open_contact(desk) -> None:
    add_contact(desk, 'Ana', '1002')
    open_contact(desk, 'Ana')
    assert desk.state.contacts.selected

    desk.ui.click('detail-back')

    assert not desk.state.contacts.selected
