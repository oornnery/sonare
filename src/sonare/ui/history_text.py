"""History > Text: the real-time text (RTT, RFC 4103) of a call, and the field to answer."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ardor import Chat, ChatInput, ChatMessage, Element

from sonare.i18n import t
from sonare.state import Sonare

if TYPE_CHECKING:
    from collections.abc import Sequence

    from sonare.journal import TextLine
    from sonare.telephony.models import CallInfo


def text_tab(s: Sonare, call: CallInfo | None, lines: Sequence[TextLine]):
    """A received line shows while it is typed; ours leaves whole, on Enter."""
    with Element('div', classes='chat-pane'):
        yield Chat(
            *(
                ChatMessage(
                    line.text,
                    role='user' if line.sent else 'assistant',
                    markdown=False,
                    time=time.strftime('%H:%M:%S', time.localtime(line.at)),
                    key=f'text-{n}',
                )
                for n, line in enumerate(lines)
            ),
            empty=t('No text yet. The other side also needs real-time text on.'),
            cls='thread',
            key='text-thread',
        )
        if call is not None:
            yield ChatInput(
                s.desk.text_draft,
                on_submit=Sonare.send_text,
                placeholder=t('Text to the other side…'),
                disabled=call.answered_at is None,
                key='text-composer',
            )
