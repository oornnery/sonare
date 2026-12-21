"""The Messages page: search, unread, links with Contacts and the send field."""

from sonare.telephony.models import DIRECT, MessageReceived, RequestResult
from test_contacts import add_contact, sent


def receive(desk, *people):
    desk.emit(
        *(
            MessageReceived('a', f'sip:{p}@pbx.test', f'oi de {p}', float(i))
            for i, p in enumerate(people, 100)
        )
    )


def listed(desk, peer) -> bool:
    try:
        desk.ui.find(f'talk-{peer}')
    except LookupError:
        return False
    return True


def test_search_filters_conversations_by_name_number_or_text(desk) -> None:
    add_contact(desk, 'Ana Lima', 'ana@pbx.test')
    receive(desk, 'ana', 'bruno')
    desk.ui.navigate('messages')
    assert listed(desk, 'ana@pbx.test')
    assert listed(desk, 'bruno@pbx.test')

    desk.ui.type('talk-search', 'lima')  # the contact's name, which is not in the number
    assert listed(desk, 'ana@pbx.test')
    assert not listed(desk, 'bruno@pbx.test')

    desk.ui.type('talk-search', 'oi de bruno')  # the text of the last message
    assert listed(desk, 'bruno@pbx.test')
    assert not listed(desk, 'ana@pbx.test')


def test_unread_count_clears_when_the_conversation_opens(desk) -> None:
    receive(desk, 'ana', 'ana', 'bruno')
    desk.ui.navigate('messages')
    assert desk.ui.find('unread-ana@pbx.test').props['text'] == '2'

    desk.ui.click('talk-ana@pbx.test')

    assert [c.unread for c in desk.state.messages.conversations if c.peer == 'ana@pbx.test'] == [0]
    assert desk.state.messages.viewing
    assert desk.state.messages.current == 'ana@pbx.test'


def test_message_arriving_in_the_open_conversation_on_the_messages_page_is_read(desk) -> None:
    receive(desk, 'ana')
    desk.ui.navigate('messages')
    desk.ui.click('talk-ana@pbx.test')
    receive(desk, 'ana')

    assert desk.state.messages.conversations[0].unread == 0


def test_contact_chat_opens_in_messages_and_back_to_the_contact(desk) -> None:
    add_contact(desk, 'Ana', 'ana@10.0.0.5')
    desk.ui.change('contact-tabs', 'chat')
    desk.ui.click('open-messages')

    assert desk.ui.page == 'messages'
    assert desk.state.messages.current == 'ana@10.0.0.5'

    desk.ui.click('open-contact')
    assert desk.ui.page == 'contacts'
    assert desk.state.contacts.tab == 'info'
    assert desk.state.contacts.contact(desk.state.contacts.selected).name == 'Ana'


def test_composer_sends_on_the_messages_page_and_failed_message_can_be_retried(desk) -> None:
    add_contact(desk, 'Ana', 'ana@10.0.0.5')
    desk.ui.change('contact-tabs', 'chat')
    desk.ui.click('open-messages')
    desk.ui.send('composer', 'submit', 'Oi')

    ((_, account, _, peer, body, key),) = sent(desk)
    assert (account, peer, body) == (DIRECT, 'ana@10.0.0.5', 'Oi')
    desk.emit(RequestResult(key, 'MESSAGE', 'sip:ana@10.0.0.5', 503, 'Indisponível', None))
    (failed,) = desk.state.messages.thread
    assert failed.status == 'failed'

    desk.ui.click(f'retry-{failed.id}')

    (again,) = desk.state.messages.thread
    assert again.id != failed.id
    assert (again.status, again.body) == ('sending', 'Oi')
    assert len(sent(desk)) == 2


def test_empty_messages_page_invites_to_pick_a_conversation(desk) -> None:
    desk.ui.navigate('messages')
    assert desk.ui.find('Escolha uma conversa')


def test_sidebar_badge_counts_unread_messages_and_clears_when_read(desk) -> None:
    desk.ui.navigate('home')
    assert desk.ui.find('Mensagens').props.get('badge') is None

    receive(desk, 'ana', 'ana', 'bruno')
    assert desk.ui.find('Mensagens').props['badge'] == '3'

    desk.ui.navigate('messages')
    desk.ui.click('talk-ana@pbx.test')
    assert desk.ui.find('Mensagens').props['badge'] == '1'
    desk.ui.click('talk-bruno@pbx.test')
    assert desk.ui.find('Mensagens').props.get('badge') is None


def test_sidebar_badge_caps_at_99_plus(desk) -> None:
    receive(desk, *['ana'] * 100)
    assert desk.ui.find('Mensagens').props['badge'] == '99+'


def test_message_bodies_are_plain_text_not_markdown(desk) -> None:
    desk.emit(MessageReceived('a', 'sip:ana@pbx.test', '*oi* #1 `x`', 100.0))
    desk.ui.navigate('messages')
    desk.ui.click('talk-ana@pbx.test')

    html = str(desk.ui.find(f'message-{desk.state.messages.thread[0].id}').props['html'])
    assert '*oi* #1 `x`' in html
    assert '<em>' not in html
    assert '<code>' not in html
