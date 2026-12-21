"""The raw text of a SIP message as colored spans: start line, headers and SDP."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from ardor import Html

if TYPE_CHECKING:
    from collections.abc import Iterator

type Span = tuple[str, str]  # (class, text)

_REQUEST = re.compile(r'^([A-Z]+)( +)(\S+)( +)(SIP/\d\.\d)$')
_STATUS = re.compile(r'^(SIP/\d\.\d)( +)(\d{3})(.*)$')
_HEADER = re.compile(r'^([A-Za-z][\w.!%*+`\'~-]*)(:)(.*)$')
_SDP = re.compile(r'^([a-z])(=)(.*)$')


def spans(line: str, tone: str, *, body: bool) -> list[Span]:
    """Spans of a line; `tone` is the response color (the ladder's), `body` marks the SDP."""
    if body:
        found = _SDP.match(line)
        return [('hl-key', found[1] + '='), ('', found[3])] if found else [('', line)]
    if found := _REQUEST.match(line):
        method, gap, uri, gap2, version = found.groups()
        return [(f'tone-{tone}', method), ('', gap + uri + gap2), ('hl-muted', version)]
    if found := _STATUS.match(line):
        version, gap, code, reason = found.groups()
        return [('hl-muted', version + gap), (f'tone-{tone} hl-code', code), ('', reason)]
    if found := _HEADER.match(line):
        return [('hl-name', found[1] + ':'), ('', found[3])]
    return [('', line)]


def lines(raw: str, tone: str) -> Iterator[list[Span]]:
    """Each line of the text, split into spans; what follows the blank line is SDP."""
    body = False
    for line in raw.split('\n'):
        yield spans(line, tone, body=body)
        body = body or not line.strip()


def render(raw: str, tone: str):
    """The text (already without credentials) as HTML; Ardor escapes each span."""
    rows = [
        t'<div class="hl-line">{[t"<span class={c}>{text}</span>" for c, text in row]}</div>'
        for row in lines(raw.strip('\n'), tone)
    ]
    return Html(t'<div class="hl-raw">{rows}</div>', key='sip-raw')
