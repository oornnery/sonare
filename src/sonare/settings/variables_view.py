"""Settings > Variables: the environment, one table of variables with the value of each editable in
place, and the dialogs to create, rename and add an environment."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Badge,
    Button,
    Card,
    DescriptionList,
    Dialog,
    Element,
    Empty,
    Input,
    Row,
    Select,
    Tabs,
    Text,
)

from sonare.accounts.importing import variable_for
from sonare.automation.check import dump
from sonare.i18n import t
from sonare.settings import variables as vars_mod
from sonare.settings.state import SettingsState

if TYPE_CHECKING:
    from sonare.state import Sonare
    from sonare.telephony.models import Account

VAR_FILTERS = [
    ('all', t('All')),
    ('text', t('Text')),
    ('secret', t('Secrets')),
    ('list', t('Lists')),
]
PLACES_SHOWN = 3  # "used in" names this many places, then an ellipsis
VALUE_DEBOUNCE_MS = 500  # a typed value is stored this long after the last key


def variables(s: Sonare):
    p = s.prefs
    yield from environment_card(p)
    used = usage_of(s)
    if not p.variables:
        yield Empty(
            icon='variable',
            title=t('No variables'),
            description=t(
                'A variable keeps a value you use in many places: write ${server} in a '
                'number, header, webhook or script step. Use New variable to create one.'
            ),
        )
    else:
        with Card(title=t('Variables')):
            with Row(gap=2, align='center', justify='between', wrap=True):
                yield Tabs(value=SettingsState.var_filter, tabs=VAR_FILTERS, key='var-filter')
                yield Input(
                    p.var_search,
                    placeholder=t('Search'),
                    type='search',
                    key='var-search',
                    width='220px',
                )
            shown = [v for v in p.variables if _shown(p, v)]
            if not shown:
                yield Text(t('Nothing found'), size='sm', muted=True)
            else:
                yield from table(p, shown, used)
    with Card(title=t('System'), description=t('Ready to use; no need to create them.')):
        yield DescriptionList({f'${{{name}}}': text for name, text in vars_mod.SYSTEM.items()})


def environment_card(p: SettingsState):
    envs = [(e, t('Default') if e == vars_mod.DEFAULT_ENV else e) for e in p.envs]
    with Card(title=t('Environment')):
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


def _shown(p: SettingsState, v: vars_mod.Variable) -> bool:
    query = p.var_search.value.strip().lower()
    kind_ok = p.var_filter == 'all' or v.kind == p.var_filter
    return kind_ok and (not query or query in v.name.lower())


# ---------------------------------------------------------------- where they are used


def account_text(a: Account) -> str:
    """What an account refers to. shortcut: its password variable is the one an import names
    after the label (`variable_for`); the reference itself sits in the vault, too slow to read for
    every account on each render."""
    return f'{json.dumps(asdict(a), default=str)} ${{{variable_for(a.label)}}}'


def usage_of(s: Sonare) -> dict[str, list[str]]:
    accounts = (
        (t('account {name}', name=v.account.label), account_text(v.account)) for v in s.accounts
    )
    scripts = ((t('script {name}', name=x.name), dump(x)) for x in s.automation.scripts)
    return vars_mod.usage((*accounts, *scripts))


def _used_in(places: list[str]) -> str:
    shown = ', '.join(places[:PLACES_SHOWN]) + ('…' if len(places) > PLACES_SHOWN else '')
    return t('used in {where}', where=shown)


# ---------------------------------------------------------------- table


def table(p: SettingsState, shown: list[vars_mod.Variable], used: dict[str, list[str]]):
    with Element('div', classes='st-vars', key='var-table'):
        with Element('div', classes='st-var st-var-head'):
            yield Text(t('Name'), size='xs', muted=True)
            yield Text(t('Value'), size='xs', muted=True)
            yield Text(t('Type'), size='xs', muted=True)
            yield Text('')
        for v in shown:
            yield variable_row(p, v, used.get(v.name, []))


def variable_row(p: SettingsState, v: vars_mod.Variable, places: list[str]):
    secret = v.kind == 'secret'
    empty = v.name not in p.secrets_set if secret else not v.value(p.env)
    with Element('div', classes='st-var', key=f'var-{v.name}'):
        with Element('div', classes='st-var-name'):
            yield Text(f'${{{v.name}}}', mono=True, size='sm', truncate=True)
            if places:
                yield Text(_used_in(places), size='xs', muted=True, truncate=True)
                if empty:
                    yield Text(
                        t('no value in this environment'),
                        size='xs',
                        css={'color': 'var(--destructive)'},
                        key=f'var-missing-{v.name}',
                    )
        if secret:
            yield from secret_cell(p, v)
        else:
            yield value_input(p, v)
        yield Badge(vars_mod.KINDS[v.kind], tone='outline')
        with Row(gap=0, justify='end'):
            for icon, tip, handler, key in ROW_ACTIONS:
                yield Button(
                    icon=icon,
                    variant='ghost',
                    size='sm',
                    tooltip=tip,
                    on_click=handler,
                    value=v.name,
                    key=f'var-{key}-{v.name}',
                )


ROW_ACTIONS = (
    ('copy', t('Copy the reference'), SettingsState.copy_reference, 'copy'),
    ('pencil', t('Edit'), SettingsState.edit_variable, 'edit'),
    ('trash-2', t('Remove'), SettingsState.ask_delete_variable, 'delete'),
)


def value_input(p: SettingsState, v: vars_mod.Variable):
    own = dict(v.values).get(p.env, '')
    inherited = p.env != vars_mod.DEFAULT_ENV and not own
    return Input(
        own,
        placeholder=v.value(p.env) if inherited and v.value(p.env) else t('empty'),
        on_change=SettingsState.set_value,
        value=v.name,
        debounce=VALUE_DEBOUNCE_MS,
        autocomplete='off',
        key=f'var-value-{v.name}',
    )


def secret_cell(p: SettingsState, v: vars_mod.Variable):
    """A secret never shows its value: only whether the vault has one. Set opens the dialog."""
    with Row(gap=2, align='center'):
        yield Input(
            '',
            readonly=True,
            placeholder=t('in the keychain') if v.name in p.secrets_set else t('not set'),
            key=f'var-value-{v.name}',
        )
        yield Button(
            t('Set'),
            variant='outline',
            size='sm',
            on_click=SettingsState.edit_variable,
            value=v.name,
            key=f'var-set-{v.name}',
        )


# ---------------------------------------------------------------- dialogs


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
        yield Input(p.var_name, label=t('Name'), placeholder=t('name'), key='var-name')
        if not p.var_editing:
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
