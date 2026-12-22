"""Scripts: the list, the page dialogs and the pinned cards on Home.

The editor lives in `editor_view`, the run in `runs_view`, the flow in `flow` (CSS: `FLOW_CSS`).
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ardor import (
    Badge,
    Button,
    Card,
    Column,
    DropdownMenu,
    Empty,
    Grid,
    Html,
    Icon,
    Input,
    MenuItem,
    MenuSeparator,
    Row,
    Tabs,
    Text,
)

from sonare.automation.catalog import summary
from sonare.automation.dialogs_view import (
    ask_dialog,
    destinations_dialog,
    new_dialog,
)
from sonare.automation.editor_view import editor
from sonare.automation.flow import FLOW_CSS, icon
from sonare.automation.model import AUTOMATIC
from sonare.automation.running import running
from sonare.automation.state import AutomationState
from sonare.desk.panes import page_top
from sonare.i18n import t

if TYPE_CHECKING:
    from sonare.automation.model import Script
    from sonare.state import Sonare

__all__ = ['FLOW_CSS', 'automation', 'pinned']
FILTERS = [('all', t('All', ctx='masc')), ('pinned', t('Pinned')), ('auto', t('Automatic'))]
ACTIONS = '7.5rem'  # the button column: fixed width, "Last run" truncates before it
RUN_LABEL = {'running': t('running…'), 'passed': t('passed'), 'failed': t('failed')}


def automation(s: Sonare):
    a = s.automation
    draft = a.work
    if draft is not None and a.current:
        yield from editor(a, draft)
    else:
        yield from script_list(a)
    yield from dialogs(a)


def dialogs(a: AutomationState):
    if a.dialog == 'new':
        yield from new_dialog()
    elif a.dialog == 'destinations':
        yield from destinations_dialog(a)
    elif a.dialog == 'ask':
        yield from ask_dialog(a)


# ---------------------------------------------------------------- list


def asks_text(script: Script) -> str:
    return ' · '.join(i.label or i.name for i in script.inputs)


def last_text(a: AutomationState, script: Script) -> tuple[str, str]:
    run = a.last_run(script.id)
    if run is None:
        return t('never ran'), ''
    when = time.strftime('%H:%M', time.localtime(run.started_at))
    if run.status == 'running':
        return RUN_LABEL['running'], 'running'
    return f'{RUN_LABEL[run.status]} · {when}', run.status


def script_list(a: AutomationState):
    yield from page_top(
        t('Scripts'),
        *list_actions(),
        description=t('Call scripts: run from the button or on their own, by trigger.'),
    )
    if not a.scripts:
        yield Empty(
            new_button('empty-new'),
            icon='scroll-text',
            title=t('No scripts yet'),
            description=t('Create a blank one or from a template, or import a file.'),
        )
        return
    with Row(gap=2, align='center', wrap=True, cls='scr-tools'):
        yield Input(
            a.query,
            placeholder=t('Search script'),
            icon='search',
            type='search',
            width='320px',
            key='scr-search',
        )
        yield Tabs(value=AutomationState.filter, tabs=FILTERS, key='scr-filter')
    rows = [sc for sc in a.scripts if _shown(a, sc)]
    if not rows:
        yield Text(t('No script matches this filter.'), size='sm', muted=True)
        return
    with Card(pad=0, key='scr-table'), Column(gap=0):
        with Row(gap=3, align='center', cls='scr-head'):
            yield Text(t('Script'), width='30%')
            yield Text(t('When it runs'), width='20%')
            with Row(cls='scr-wide', width='18%'):
                yield Text(t('Prompt'))
            yield Text(t('Last run'), grow=True)
            yield Text('', width=ACTIONS)
        for sc in rows:
            yield from list_row(a, sc)


def new_button(key: str) -> Button:
    return Button(
        t('New script'),
        icon='plus',
        variant='default',
        size='sm',
        on_click=AutomationState.open_new,
        key=key,
    )


def list_actions():
    yield Button(
        t('Import'),
        icon='upload',
        variant='outline',
        size='sm',
        on_click=AutomationState.ask_import,
        key='scr-import',
    )
    yield Button(
        t('Authorized destinations'),
        icon='shield-check',
        variant='outline',
        size='sm',
        on_click=AutomationState.show_dialog,
        value='destinations',
        key='scr-destinations',
    )
    yield new_button('scr-new')


def _shown(a: AutomationState, sc: Script) -> bool:
    needle = a.query.value.strip().lower()
    if a.filter == 'pinned' and not sc.pinned:
        return False
    if a.filter == 'auto' and sc.mode not in AUTOMATIC:
        return False
    return not needle or needle in f'{sc.name} {sc.description} {summary(sc.trigger)}'.lower()


def list_row(a: AutomationState, sc: Script):
    asks = asks_text(sc)
    text, status = last_text(a, sc)
    live = status == 'running' and running()
    with Row(gap=3, align='center', cls='scr-row', key=f'scr-{sc.id}'):
        pin = (
            t'<span class="scr-pin" title="{t("Pinned to Home")}">{icon("pin")}</span>'
            if sc.pinned
            else ''
        )
        dirty = (
            t'<span class="scr-dirty">{t("unsaved")}</span>'
            if a.dirty() and a.current == sc.id
            else ''
        )
        name = Html(
            t'<div class="scr-name" onclick={AutomationState.open}><b>{sc.name}</b>{pin}{dirty}'
            t'<small>{sc.description}</small></div>',
            width='30%',
            key=f'scr-open-{sc.id}',
        )
        for event in list(name.events):
            name.on(event, AutomationState.open, sc.id)
        yield name
        with Row(gap=2, align='center', width='20%'):
            yield Text(summary(sc.trigger) or t('manual'), size='sm', truncate=True)
            if sc.mode in AUTOMATIC:
                yield _active_badge(sc)
        with Row(gap=1, align='center', width='18%', cls='scr-wide'):
            if asks:
                yield Icon('text-cursor-input', size=14)
            yield Text(asks or '—', size='sm', muted=True, truncate=True)
        yield Html(
            t'<span class="scr-last"><i class={["scr-dot", status and f"is-{status}"]}></i>'
            t'{text}</span>',
            grow=True,
            css={'min-width': '0'},
        )
        with Row(gap=1, align='center', justify='end', width=ACTIONS):
            yield from row_actions(sc, asks, live)


def _active_badge(sc: Script):
    return Badge(
        t('active') if sc.active else t('off'), tone='secondary' if sc.active else 'outline'
    )


def row_actions(sc: Script, asks: str, live: bool):
    if live:
        yield Button(
            icon='square',
            variant='destructive',
            size='sm',
            tooltip=t('Stop'),
            on_click=AutomationState.cancel,
            key=f'scr-stop-{sc.id}',
        )
    else:
        yield Button(
            icon='play',
            variant='outline',
            size='sm',
            disabled=running(),
            tooltip=t('Run (asks {asks})', asks=asks) if asks else t('Run'),
            on_click=AutomationState.request_run,
            value=sc.id,
            key=f'scr-run-{sc.id}',
        )
    yield Button(
        icon='pin-off' if sc.pinned else 'pin',
        variant='ghost',
        size='sm',
        tooltip=t('Remove from Home') if sc.pinned else t('Pin to Home'),
        on_click=AutomationState.toggle_pin,
        value=sc.id,
        key=f'scr-pin-{sc.id}',
    )
    yield DropdownMenu(
        trigger_icon='ellipsis',
        align='end',
        key=f'scr-menu-{sc.id}',
        items=[
            MenuItem(t('Open'), AutomationState.open, sc.id, icon='pencil'),
            MenuItem(t('Duplicate'), AutomationState.duplicate_script, sc.id, icon='files'),
            MenuSeparator(),
            MenuItem(
                t('Delete…'),
                AutomationState.ask_delete,
                sc.id,
                icon='trash',
                destructive=True,
            ),
        ],
    )


# ---------------------------------------------------------------- Home


def pinned(s: Sonare):
    """The cards of the pinned scripts, with the run button (asks for the inputs, if any)."""
    a = s.automation
    shown = [sc for sc in a.scripts if sc.pinned]
    if not shown:
        yield Text(t('No script pinned. Pin one on the Scripts page.'), size='sm', muted=True)
    with Grid(cols=2, gap=2):
        for sc in shown:
            text, status = last_text(a, sc)
            with Card(pad=3, key=f'pinned-{sc.id}'), Row(gap=3, align='center'):
                yield Html(t'<i class={["scr-dot", status and f"is-{status}"]}></i>')
                with Column(gap=0, grow=True):
                    yield Text(sc.name, weight='medium', truncate=True)
                    with Row(gap=1, align='center'):
                        if sc.inputs:
                            yield Icon('text-cursor-input', size=12, tooltip=asks_text(sc))
                        yield Text(text, size='xs', muted=True)
                yield Button(
                    icon='play',
                    variant='outline',
                    size='sm',
                    disabled=running(),
                    tooltip=t('Run'),
                    on_click=AutomationState.request_run,
                    value=sc.id,
                    key=f'pinned-run-{sc.id}',
                )
    if a.dialog == 'ask':
        yield from ask_dialog(a)
