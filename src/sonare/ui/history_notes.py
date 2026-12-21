"""A History call's Notes tab: free text and tags, stored with the call."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import TYPE_CHECKING

from ardor import Button, Field, Input, Row, Text, TextArea, toast

from sonare.i18n import t
from sonare.runtime import rt

if TYPE_CHECKING:
    from sonare.state import Sonare
    from sonare.telephony.models import CallRecord

MAX_NOTES = 4000
MAX_TAGS = 20
MAX_TAG = 32
DEBOUNCE_MS = 300  # the text arrives before the Save click
_CONTROL = re.compile(r'[\x00-\x08\x0b-\x1f\x7f]')  # newline and tab stay


def clean(notes: str, tags: str) -> tuple[str, str]:
    """Notes and tags ready to store; `ValueError` carries the message."""
    text = _CONTROL.sub('', notes).strip()
    if len(text) > MAX_NOTES:
        raise ValueError(t('The notes are longer than {limit} characters', limit=MAX_NOTES))
    found: dict[str, str] = {}
    for raw in tags.split(','):
        tag = ' '.join(_CONTROL.sub('', raw).split())
        if len(tag) > MAX_TAG:
            raise ValueError(t('A tag is longer than {limit} characters', limit=MAX_TAG))
        if tag:
            found.setdefault(tag.casefold(), tag)
    if len(found) > MAX_TAGS:
        raise ValueError(t('At most {n} tags per call', n=MAX_TAGS))
    return text, ', '.join(found.values())


def tags_of(r: CallRecord) -> list[str]:
    return [tag.strip() for tag in r.tags.split(',') if tag.strip()]


def save(s: Sonare, call_id: int) -> None:
    d = s.diag
    try:
        notes, tags = clean(d.note.value, d.note_tags.value)
    except ValueError as exc:
        toast(str(exc), tone='warning')
        return
    rt().store.set_notes(call_id, notes, tags)

    def updated(r: CallRecord) -> CallRecord:
        return replace(r, notes=notes, tags=tags) if r.id == call_id else r

    s.history = tuple(updated(r) for r in s.history)
    if d.record is not None:
        d.record = updated(d.record)
    d.note, d.note_tags = Field(notes), Field(tags)
    toast(t('Notes saved'), tone='success')


def notes_tab(s: Sonare, r: CallRecord | None):
    if r is None:
        yield Text(t('Notes are available once the call ends.'), size='sm', muted=True)
        return
    d = s.diag
    dirty = (d.note.value, d.note_tags.value) != (r.notes, r.tags)
    yield TextArea(
        d.note, label=t('Notes'), placeholder=t('What happened on this call'), rows=6,
        debounce=DEBOUNCE_MS,
        key='call-notes',
    )  # fmt: skip
    yield Input(
        d.note_tags,
        label=t('Tags'),
        description=t('Comma-separated. They show in the list and in the search.'),
        placeholder=t('echo, customer, test'),
        debounce=DEBOUNCE_MS,
        key='call-tags',
    )
    with Row(justify='end'):
        yield Button(
            t('Save'), icon='check', on_click=save, value=r.id, disabled=not dirty,
            key='save-notes',
        )  # fmt: skip
