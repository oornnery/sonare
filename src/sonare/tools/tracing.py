"""The Trace tab: a SIP trace from outside, pasted or opened as a .pcap, drawn as a ladder."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import Alert, Button, Element, Row, Spacer, Text, TextArea
from simple_phone import redact

from sonare.diagnostics import export, highlight, trace
from sonare.diagnostics import views as diag
from sonare.diagnostics.findings import findings
from sonare.i18n import t
from sonare.tools.state import ToolsState

if TYPE_CHECKING:
    from sonare.state import Sonare

PLACEHOLDER = (
    '2026/12/22 10:00:00.100000 10.0.0.2:5060 -> 203.0.113.9:5060\n'
    'INVITE sip:1002@pbx.example.com SIP/2.0\n...'
)


def trace_tab(s: Sonare):
    ts = s.tools
    with Row(gap=2, align='center'):
        yield Button(
            t('Open a .pcap...'), icon='folder-open', variant='outline', size='sm',
            key='trace-open', on_click=ToolsState.open_trace,
        )  # fmt: skip
        if ts.trace_name:
            yield Text(ts.trace_name, size='sm', mono=True, key='trace-name')
        yield Spacer()
        if ts.trace_name or ts.trace.value:
            yield Button(
                t('Clear'), icon='x', variant='ghost', size='sm', key='trace-clear',
                on_click=ToolsState.clear_trace,
            )  # fmt: skip
    if not ts.trace_file:
        yield TextArea(
            ts.trace, label=t('Pasted trace'), rows=8, key='trace-input', placeholder=PLACEHOLDER
        )
    messages = ts.trace_file or trace.parse(ts.trace.value)
    if not messages:
        yield Text(
            t(
                'Paste SIP messages from sngrep, ngrep or an Asterisk log, or open a .pcap. '
                'Nothing leaves this machine.'
            ),
            size='sm',
            muted=True,
        )
        return
    for n, found in enumerate(findings(messages)):
        yield Alert(found.text, tone=found.tone, key=f'trace-finding-{n}')
    chosen = s.diag.message if 0 <= s.diag.message < len(messages) else len(messages) - 1
    sides = ((t('Left side'), export.local_address(messages)), (t('Right side'), ''))
    with Element('div', classes='trace-pane', key='trace-ladder'):
        yield diag.ladder(chosen, diag.trace_lines(messages), messages, sides)
    m = messages[chosen]
    raw = redact(m.raw).replace('\r\n', '\n')
    yield Text(diag.message_title(m), size='sm', weight='medium', key='trace-title')
    yield highlight.render(raw, diag.tone_of(m))
