"""A call's detail in History: header, metrics, buttons and tabs."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Avatar,
    Badge,
    Button,
    Column,
    DropdownMenu,
    Element,
    Empty,
    Grid,
    Html,
    Log,
    MenuItem,
    Popover,
    Row,
    Spacer,
    Tabs,
    Text,
    navigate,
)

from sonare.contacts import bridge
from sonare.contacts import store as contact_store
from sonare.desk.panes import panes
from sonare.desk.state import DeskState
from sonare.diagnostics import export
from sonare.diagnostics import views as diag
from sonare.diagnostics.findings import findings
from sonare.diagnostics.state import CLOSED, RECORD, DiagState
from sonare.fmt import clock, party
from sonare.i18n import t
from sonare.runtime import rt
from sonare.settings.views import gains
from sonare.state import Sonare
from sonare.ui.history_compare import compare_tab, sdp_tab
from sonare.ui.history_notes import notes_tab
from sonare.ui.history_stats import metrics_row
from sonare.ui.history_summary import summary_text
from sonare.ui.history_text import text_tab
from sonare.ui.player import player_bar
from sonare.ui.views import KEYPAD, call_state

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ardor.components.content import Tone

    from sonare.journal import TextLine
    from sonare.telephony.models import CallInfo, CallRecord, Digit, RtpSample, SipMsg

# ladder and message side by side only when each pane has the width for what it shows
TRACE_STACK_BELOW = '60rem'
TABS = [
    ('ladder', 'Ladder SIP'),
    ('log', t('Log')),
    ('sdp', 'SDP'),
    ('rtp', t('RTP report')),
    ('notes', t('Notes')),
]
COMPARE = ('compare', t('Compare'))  # only a call from history has another to stand beside
TEXT = ('text', t('Text'))  # real-time text: only with an account that offers it, or some text


@dataclass(frozen=True)
class Shown:
    """The call open on the right: one in progress, one from history, or both."""

    call: CallInfo | None
    record: CallRecord | None
    sip: Sequence[SipMsg]
    rtp: Sequence[RtpSample]
    dtmf: Sequence[Digit] = ()

    @property
    def remote(self) -> str:
        return self.call.remote if self.call else (self.record.remote if self.record else '')


def shown(s: Sonare) -> Shown | None:
    d, journal = s.diag, rt().journal
    if d.selected == CLOSED:
        return None
    if d.selected == RECORD and d.record is not None:
        return Shown(None, d.record, d.sip, d.rtp, journal.dtmf.get(d.record.ref, ()))
    call = next((c for c in s.calls if c.call_id and c.call_id == d.selected), None)
    call = call or (s.calls[0] if s.calls and not d.selected else None)
    if call is not None:
        sip, rtp = journal.sip.get(call.call_id, ()), journal.rtp.get(call.ref, ())
        return Shown(call, None, sip, rtp, journal.dtmf.get(call.ref, ()))
    record = next((r for r in s.history if r.call_id and r.call_id == d.selected), None)
    if record is not None:
        return Shown(None, record, journal.sip.get(record.call_id, ()), (), ())
    return None


# ---------------------------------------------------------------- header


def status(s: Sonare, x: Shown) -> tuple[str, Tone]:
    """The call badge and its color: the state, or how it ended, with the code."""
    if x.call is not None:
        return call_state(s, x.call), 'secondary'
    r = x.record
    if r is None:
        return '', 'outline'
    if r.answered_at is not None:
        return t('Ended'), 'secondary'
    if r.incoming:
        return t('Missed'), 'destructive'
    return (
        t('Failed {code}', code=r.code) if r.code is not None else t('Not completed')
    ), 'destructive'


def call_card(s: Sonare, x: Shown):
    label, tone = status(s, x)
    with Element('div', classes='chead'):
        yield Avatar(name=party(x.remote), size=10)
        with Element('div', classes='grow'), Column(gap=1):
            with Row(gap=2, align='center'):
                yield Text(party(x.remote), size='lg', weight='semibold', truncate=True)
                yield Badge(label, tone=tone)
                if x.call is not None and x.call.recording:
                    yield Badge(t('Recording', ctx='verb'), tone='outline', dot='destructive')
            yield Text(subtitle(s, x), size='xs', muted=True, truncate=True)
        yield Html(t'<span class="big-timer">{timer(s, x)}</span>', key='timer')
        yield Button(
            icon='x',
            variant='ghost',
            size='sm',
            tooltip=t('Close'),
            on_click=DiagState.close,
            key='close-call',
        )
    yield metrics_row(x)
    if x.call is not None and x.call.answered_at is not None:
        yield levels(s, x.call)
    if x.record is not None and x.record.recording:
        yield player_bar(x.record.recording)
    yield Element('div', *buttons(s, x), classes='actions', key='call-actions')
    if x.call is not None and s.desk.keypad:
        yield Grid(
            *(
                Button(
                    digit,
                    variant='outline',
                    on_click=Sonare.press,
                    value=digit,
                    key=f'dtmf-{digit}',
                )
                for digit in KEYPAD
            ),
            cols=6,
            gap=2,
            key='dtmf-pad',
        )


def levels(s: Sonare, call: CallInfo) -> Row:
    """How loud each side is now, and the volume, which applies to the call at once."""
    seen = s.levels if s.levels is not None and s.levels.ref == call.ref else None
    sent, received = (seen.sent, seen.received) if seen else (0, 0)
    bars = [
        t'<span class="level">{name}<i style={f"--level: {value / 100}"}></i></span>'
        for name, value in ((t('Microphone'), sent), (t('Other side'), received))
    ]
    return Row(
        Html(t'<div class="levels">{bars}</div>', key='levels', grow=True),
        Popover(
            Element('div', *gains(s), classes='gains'),
            trigger_text=t('Volume'),
            trigger_icon='volume-2',
            variant='ghost',
            size='sm',
            align='end',
            key='call-volume',
        ),
        gap=3,
        align='center',
    )


def subtitle(s: Sonare, x: Shown) -> str:
    if x.call is not None:
        way = t('Received on') if x.call.incoming else t('Going out through')
        return f'{way} {s.label_of(x.call.account_id)} · Call-ID {x.call.call_id or "—"}'
    r = x.record
    if r is None:
        return ''
    way = t('Received on') if r.incoming else t('Made by')
    when = time.strftime('%d/%m/%Y %H:%M:%S', time.localtime(r.started_at))
    return f'{way} {r.account_label} · {when} · Call-ID {r.call_id or "—"}'


def timer(s: Sonare, x: Shown) -> str:
    if x.call is not None:
        return clock(s.now - x.call.answered_at) if x.call.answered_at is not None else '00:00'
    return clock(x.record.duration) if x.record is not None else '00:00'


# ---------------------------------------------------------------- buttons


def buttons(s: Sonare, x: Shown):
    call, r = x.call, x.record
    menu = DropdownMenu(
        trigger_icon='ellipsis',
        key=f'more-{call.ref if call else (r.id if r else 0)}',
        items=list(more_items(s, x)),
    )
    if call is None:  # ended call: only what works
        yield menu
        yield Spacer()
        if r is not None:
            yield from ended_buttons(r)
        return
    # buttons wrap inside the group; Hang up always stays at the end of the first row
    yield Element('div', *live_buttons(s, call), menu, classes='actions grow')
    yield from call_end_buttons(call)


def live_buttons(s: Sonare, call: CallInfo):
    ref = call.ref
    live = call.answered_at is not None
    for label, icon, on, handler, key in (
        (t('Mute'), 'mic-off' if call.muted else 'mic', call.muted, Sonare.toggle_mute, 'mute'),
        (t('Hold'), 'play' if call.held else 'pause', call.held, Sonare.toggle_hold, 'hold'),
    ):
        yield Button(
            label,
            icon=icon,
            variant='secondary' if on else 'outline',
            on_click=handler,
            value=ref,
            disabled=not live,
            key=f'{key}-{ref}',
        )
    yield Button(
        t('Keypad'),
        icon='grip',
        variant='secondary' if live and s.desk.keypad else 'outline',
        on_click=DeskState.toggle_keypad,
        disabled=not live,
        key='keypad',
    )
    yield Button(
        t('Transfer'),
        icon='arrow-left-right',
        variant='outline',
        on_click=Sonare.ask_transfer,
        value=ref,
        disabled=not live,
        key=f'transfer-{ref}',
    )
    if live:
        yield Button(
            t('Stop recording') if call.recording else t('Record'),
            icon='circle-dot',
            variant='secondary' if call.recording else 'outline',
            on_click=Sonare.toggle_record,
            value=ref,
            key=f'record-{ref}',
        )
        yield Button(
            t('Stop audio') if call.playing else t('Play audio'),
            icon='square' if call.playing else 'music',
            variant='secondary' if call.playing else 'outline',
            tooltip=Path(call.playing).name if call.playing else t('Sends a WAV to the other side'),
            on_click=Sonare.toggle_play,
            value=ref,
            key=f'play-{ref}',
        )


def ended_buttons(r: CallRecord):
    yield Button(
        t('Call again'),
        icon='phone',
        variant='primary',
        on_click=Sonare.dial_typed,
        value=r.remote,
        key=f'redial-{r.id}',
    )


def call_end_buttons(call: CallInfo):
    ref = call.ref
    if call.ringing:
        yield Button(
            t('Answer'),
            icon='phone',
            variant='primary',
            on_click=Sonare.answer,
            value=ref,
            key=f'card-answer-{ref}',
        )
    yield Button(
        t('Hang up'),
        icon='phone-off',
        variant='destructive',
        on_click=Sonare.reject if call.ringing else Sonare.hangup,
        value=ref,
        key=f'hangup-{ref}',
    )


def contact_of(s: Sonare, number: str) -> None:
    """Opens the contact that owns the number, or the form of a new one already filled in."""
    owner = contact_store.owner_of((number,), s.contacts.items)
    navigate('contacts')
    if owner is not None:
        bridge.open_contact(s, owner.id)
    else:
        s.contacts.new_with(number)


def more_items(s: Sonare, x: Shown):
    """The "…": copy, contact and message; then the live call's or the ended call's."""
    owner = contact_store.owner_of((x.remote,), s.contacts.items)
    call_id = x.call.call_id if x.call else (x.record.call_id if x.record else '')
    yield MenuItem(t('Copy the number'), DiagState.copy_text, value=party(x.remote), icon='copy')
    yield MenuItem(
        t('Copy the Call-ID'), DiagState.copy_text, value=call_id, icon='copy', disabled=not call_id
    )
    yield MenuItem(
        t('Copy summary'),
        DiagState.copy_text,
        value=summary_text(s, x),
        icon='clipboard-list',
    )
    label = t('Open the contact') if owner else t('Save as contact')
    yield MenuItem(label, contact_of, value=x.remote, icon='user-plus')
    yield MenuItem(t('Send a message'), bridge.chat_with, value=x.remote, icon='message-square')
    if x.call is not None:
        yield from call_items(s, x.call)
        return
    if x.record is not None:
        yield MenuItem(
            t('Export all in a .zip'),
            DiagState.export_package,
            value=summary_text(s, x),
            icon='package',
        )
        yield MenuItem(t('Export the ladder'), DiagState.export_ladder, icon='file-text')
        yield MenuItem(t('Export the SIP messages'), DiagState.export_sip, icon='file-code')
        yield MenuItem(t('Export as PCAP (SIP only)'), DiagState.export_pcap, icon='network')
        if x.record.ref in rt().engine.captures:
            yield MenuItem(
                t('Export as PCAP (with audio)'), DiagState.export_capture, icon='audio-lines'
            )
        yield MenuItem(t('Export as a SIPp scenario'), DiagState.export_sipp, icon='repeat')
        yield MenuItem(t('Export the report'), DiagState.export_report, icon='file-json')
        yield MenuItem(
            t('Remove from history'),
            Sonare.delete_call,
            value=x.record.id,
            icon='x',
            destructive=True,
        )


def call_items(s: Sonare, call: CallInfo):
    answered = [c for c in s.calls if c.answered_at is not None]
    if len(answered) == 2 and call.answered_at is not None:
        yield MenuItem(
            t('Attended transfer'),
            Sonare.attended_transfer,
            value=call.ref,
            icon='phone-forwarded',
        )
    if len(answered) > 1 and s.conference:
        yield MenuItem(t('Split the conference'), Sonare.split_calls, icon='split')
    elif len(answered) > 1:
        yield MenuItem(t('Conference'), Sonare.merge_calls, icon='merge')


# ---------------------------------------------------------------- tabs


def parties(s: Sonare, x: Shown) -> tuple[tuple[str, str], tuple[str, str]]:
    """Both sides of the ladder: name and address."""
    account = x.call.account_id if x.call else (x.record.account_id if x.record else '')
    name = x.record.account_label if x.record else s.label_of(account)
    return (name, export.local_address(x.sip)), (party(x.remote), '')


def text_of(x: Shown) -> Sequence[TextLine]:
    owner = x.call or x.record
    return rt().journal.texts.get(owner.ref, ()) if owner else ()


def has_text(s: Sonare, x: Shown) -> bool:
    call = x.call
    offers = call is not None and any(
        v.account.id == call.account_id and v.account.rtt for v in s.accounts
    )
    return offers or bool(text_of(x))


def detail(s: Sonare, x: Shown):
    d = s.diag
    with Element('div', classes='trace-tabs'):
        tabs = [*TABS, COMPARE] if x.record and not x.call else [*TABS]
        if has_text(s, x):
            tabs.append(TEXT)
        yield Tabs(value=DiagState.tab, tabs=tabs, key='trace-tab')
        if d.tab == 'ladder':
            yield Html(
                t'<span class="legend"><span><i class="lg"></i>SIP</span>'
                t'<span><i class="lg lg-rtp"></i>RTP</span>'
                t'<span><i class="lg lg-dtmf"></i>DTMF</span></span>'
            )
    if d.tab == 'notes':
        yield from notes_tab(s, x.record)
    elif d.tab == 'rtp':
        with Element('div', classes='rtp-pane'):
            yield from diag.rtp(x.rtp)
    elif d.tab == 'log':
        yield from call_log(x.sip, x.record)
    elif d.tab == 'sdp':
        yield from sdp_tab(x.sip)
    elif d.tab == 'compare' and x.record:
        yield from compare_tab(s, x.record, x.sip)
    elif d.tab == 'text' and has_text(s, x):
        yield from text_tab(s, x.call, text_of(x))
    elif not x.sip:
        yield Text(t('No SIP messages for this call.'), size='sm', muted=True)
    else:
        lines = diag.trace_lines(x.sip, x.rtp, x.dtmf, ended=x.record is not None)
        last = max((line.index for line in lines if line.index is not None), default=-1)
        chosen = d.message if 0 <= d.message < len(x.sip) else last
        with (
            Element('div', classes='trace'),
            panes(s, 'trace', 'trace-grid', stack_below=TRACE_STACK_BELOW),
        ):
            with Element('div', classes='trace-pane'):
                yield diag.ladder(chosen, lines, x.sip, parties(s, x))
            yield from diag.message_detail(d.detail, x.sip[chosen])


def call_log(messages: Sequence[SipMsg], record: CallRecord | None = None):
    if not messages:
        yield Empty(icon='scroll-text', title=t('No events for this call'))
        return
    for n, found in enumerate(findings(messages, record)):
        yield Alert(found.text, tone=found.tone, key=f'finding-{n}')
    repeated = export.retransmissions(messages)
    lines = [
        f'{export.stamp(m.at)} {"→" if m.outgoing else "←"} {m.peer:<21} {m.label}'
        f'{" (SDP)" if m.has_sdp else ""}{" (retransmission)" if i in repeated else ""}'
        for i, m in enumerate(messages)
    ]
    yield Log(lines, follow=False, height='max(16rem, calc(100vh - 26rem))', key='call-log')
