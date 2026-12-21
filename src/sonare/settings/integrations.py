"""Settings > Variables and Settings > Webhooks: lists, cards and dialogs."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Badge,
    Button,
    Card,
    Checkbox,
    Code,
    Column,
    DescriptionList,
    Dialog,
    Empty,
    Grid,
    Input,
    Row,
    Select,
    Spacer,
    Switch,
    Text,
    ToggleGroup,
)

from sonare.i18n import t
from sonare.settings import variables as vars_mod
from sonare.settings import webhooks as hooks_mod
from sonare.settings.state import SettingsState

if TYPE_CHECKING:
    from sonare.settings.webhooks import Webhook
    from sonare.state import Sonare


VAR_FILTERS = [
    ('all', t('All')),
    ('text', t('Text')),
    ('secret', t('Secrets')),
    ('list', t('Lists')),
]


def variables(s: Sonare):
    p = s.prefs
    yield from environment_card(p)
    with Card(title=t('Variables')):
        with Row(gap=2, align='center'):
            yield ToggleGroup(
                SettingsState.var_filter, VAR_FILTERS, required=True, key='var-filter'
            )
            yield Spacer()
            yield Input(
                p.var_search,
                placeholder=t('Search'),
                type='search',
                key='var-search',
                width='220px',
            )
        shown = [v for v in p.variables if _var_shown(p, v)]
        if not p.variables:
            yield Text(
                t('No variables. Use New variable to create the first one.'),
                size='sm',
                muted=True,
            )
        elif not shown:
            yield Text(t('Nothing found'), size='sm', muted=True)
        for variable in shown:
            yield variable_row(p, variable)
    with Card(
        title=t('System'),
        description=t('Ready to use; no need to create them.'),
    ):
        yield DescriptionList({f'${{{name}}}': text for name, text in vars_mod.SYSTEM.items()})


def environment_card(p: SettingsState):
    envs = [(e, t('Default') if e == vars_mod.DEFAULT_ENV else e) for e in p.envs]
    with Card(
        title=t('Environment'),
        description=t('Each environment keeps its own value for each variable.'),
    ):
        with Row(gap=2, align='end'):
            yield Select(
                p.env,
                envs,
                label=t('Environment in use'),
                on_change=SettingsState.choose_env,
                key='env',
                width='280px',
            )
            yield Button(
                t('New environment'),
                icon='plus',
                variant='outline',
                size='sm',
                on_click=SettingsState.new_env,
                key='new-env',
            )
        hint = (
            t('Values used when the environment has none of its own.')
            if p.env == vars_mod.DEFAULT_ENV
            else t('No value here, the Default one applies.')
        )
        yield Text(hint, size='xs', muted=True)


def _var_shown(p: SettingsState, v: vars_mod.Variable) -> bool:
    query = p.var_search.value.strip().lower()
    kind_ok = p.var_filter == 'all' or v.kind == p.var_filter
    return kind_ok and (not query or query in v.name.lower())


def variable_row(p: SettingsState, v: vars_mod.Variable):
    value = '•••' if v.kind == 'secret' else v.value(p.env)
    with Row(gap=3, align='center', key=f'var-{v.name}'):
        with Column(gap=0, grow=True):
            yield Text(f'${{{v.name}}}', mono=True, size='sm')
            yield Text(value or t('empty'), mono=True, size='xs', muted=True, truncate=True)
        yield Badge(vars_mod.KINDS[v.kind], tone='outline')
        yield Button(
            icon='pencil',
            variant='ghost',
            size='sm',
            tooltip=t('Edit'),
            on_click=SettingsState.edit_variable,
            value=v.name,
            key=f'var-edit-{v.name}',
        )
        yield Button(
            icon='copy',
            variant='ghost',
            size='sm',
            tooltip=t('Duplicate'),
            on_click=SettingsState.duplicate_variable,
            value=v.name,
            key=f'var-copy-{v.name}',
        )
        yield Button(
            icon='trash-2',
            variant='ghost',
            size='sm',
            tooltip=t('Remove'),
            on_click=SettingsState.delete_variable,
            value=v.name,
            key=f'var-delete-{v.name}',
        )


def variable_dialog(p: SettingsState):
    title = t('Edit ${{{name}}}', name=p.var_editing) if p.var_editing else t('New variable')
    env = t('Default') if p.env == vars_mod.DEFAULT_ENV else p.env
    with Dialog(
        open=p.var_open,
        on_change=SettingsState.close_variable,
        title=title,
        description=t('Value in environment {env}.', env=env),
        key='var-dialog',
    ):
        if p.var_error:
            yield Alert(p.var_error, tone='destructive')
        if not p.var_editing:
            yield Input(p.var_name, label=t('Name'), placeholder=t('name'), key='var-name')
            yield Select(
                SettingsState.var_kind,
                list(vars_mod.KINDS.items()),
                label=t('Type'),
                key='var-kind',
            )
        yield variable_value_input(p)
        with Row(justify='end'):
            yield Button(t('Cancel'), variant='ghost', on_click=SettingsState.close_variable)
            yield Button(
                t('Save'),
                variant='primary',
                on_click=SettingsState.save_variable,
                key='var-save',
            )


def variable_value_input(p: SettingsState):
    secret = p.var_kind == 'secret'
    if secret:
        placeholder = t('in the vault: empty keeps it') if p.var_editing else t('secret value')
        description = t('Secret goes to the system vault; never to the database or to exports.')
    else:
        placeholder = t('a, b, c') if p.var_kind == 'list' else t('empty')
        description = None
    return Input(
        p.var_value,
        label=t('Value'),
        type='password' if secret else 'text',
        key='var-value',
        autocomplete='off',
        placeholder=placeholder,
        description=description,
    )


def env_dialog(p: SettingsState):
    with Dialog(
        open=p.env_open,
        on_change=SettingsState.close_env,
        title=t('New environment'),
        description=t('Lab, staging, production…'),
        key='env-dialog',
    ):
        if p.var_error:
            yield Alert(p.var_error, tone='destructive')
        yield Input(
            p.env_name,
            label=t('Name'),
            placeholder=t('lab, prod…'),
            key='env-name',
            description=t(
                'Each environment keeps its own value for each variable. '
                'Without a value, the Default one applies.'
            ),
        )
        with Row(justify='end'):
            yield Button(t('Cancel'), variant='ghost', on_click=SettingsState.close_env)
            yield Button(
                t('Create'), variant='primary', on_click=SettingsState.save_env, key='env-save'
            )


# ---------------------------------------------------------------- audio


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


# ---------------------------------------------------------------- general and appearance
