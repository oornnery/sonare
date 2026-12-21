"""Settings > Webhooks: the list, the cards and the dialog."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Button,
    Card,
    Checkbox,
    Code,
    Dialog,
    Empty,
    Grid,
    Input,
    Row,
    Switch,
    Text,
)

from sonare.i18n import t
from sonare.settings import webhooks as hooks_mod
from sonare.settings.state import SettingsState

if TYPE_CHECKING:
    from sonare.settings.webhooks import Webhook
    from sonare.state import Sonare


def webhooks(s: Sonare):
    p = s.prefs
    if not p.hooks:
        yield Empty(
            icon='webhook',
            title=t('No webhook'),
            description=t('Use New webhook to notify another system about calls.'),
        )
    status = dict(p.hook_status)
    for index, hook in enumerate(p.hooks, 1):
        yield hook_card(index, hook, status.get(hook.id, ''))
    with Card(
        title=t('Format'),
        description=t(
            'Headers: Content-Type: application/json, X-Sonare-Event and, with '
            'a secret, X-Sonare-Signature: sha256=HMAC of the body.'
        ),
    ):
        yield Code(json.dumps(hooks_mod.SAMPLE, indent=2, ensure_ascii=False), lang='json')


HOOK_ACTIONS = (
    ('send', t('Send a test event'), SettingsState.test_hook, 'test'),
    ('pencil', t('Edit'), SettingsState.edit_hook, 'edit'),
    ('copy', t('Duplicate (the copy starts off)'), SettingsState.duplicate_hook, 'copy'),
    ('trash-2', t('Remove'), SettingsState.delete_hook, 'delete'),
)


def hook_card(index: int, hook: Webhook, status: str):
    no_events = t('no event checked')
    events = ', '.join(hooks_mod.EVENTS[e] for e in hook.events) or no_events
    with (
        Card(title=t('Webhook {n}', n=index), description=hook.url, key=f'hook-{hook.id}'),
        Row(gap=2, align='center'),
    ):
        yield Text(events, size='xs', muted=True, grow=True)
        if status:
            yield Text(status, size='xs', mono=True, key=f'hook-status-{hook.id}')
        yield Switch(
            hook.enabled,
            on_change=SettingsState.toggle_hook,
            value=hook.id,
            key=f'hook-on-{hook.id}',
        )
        for icon, tip, handler, name in HOOK_ACTIONS:
            yield Button(
                icon=icon,
                variant='ghost',
                size='sm',
                tooltip=tip,
                on_click=handler,
                value=hook.id,
                key=f'hook-{name}-{hook.id}',
            )


def hook_dialog(p: SettingsState):
    with Dialog(
        open=p.hook_open,
        on_change=SettingsState.close_hook,
        title=t('Edit webhook') if p.hook_id else t('New webhook'),
        key='hook-dialog',
    ):
        if p.hook_error:
            yield Alert(p.hook_error, tone='destructive')
        yield Input(
            p.hook_url,
            label='URL',
            placeholder='https://exemplo.com/hooks/sonare',
            key='hook-url',
        )
        yield Input(
            p.hook_secret,
            label=t('Secret'),
            placeholder='${webhook_secret}',
            key='hook-secret',
            description=t(
                'Use a secret-type variable, such as ${webhook_secret}. It '
                'signs the body with HMAC-SHA256 in the X-Sonare-Signature '
                'header.'
            ),
        )
        yield Text(t('Events'), weight='medium', size='sm')
        with Grid(cols=2, gap=1):
            for event, label in hooks_mod.EVENTS.items():
                yield Checkbox(
                    event in p.hook_events,
                    label,
                    on_change=SettingsState.toggle_hook_event,
                    value=event,
                    key=f'hook-event-{event}',
                )
        with Row(justify='end'):
            yield Button(t('Cancel'), variant='ghost', on_click=SettingsState.close_hook)
            yield Button(
                t('Save'),
                variant='primary',
                on_click=SettingsState.save_hook,
                key='hook-save',
            )
