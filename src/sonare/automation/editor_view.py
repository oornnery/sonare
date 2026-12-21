"""The script editor: top bar, step palette, flow, properties and dialogs."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import (
    Badge,
    Button,
    Column,
    DropdownMenu,
    Icon,
    Input,
    Item,
    MenuItem,
    MenuLabel,
    MenuSeparator,
    Row,
    Select,
    Spacer,
    Switch,
    Text,
    Toggle,
)

from sonare.automation.catalog import GROUP_NAMES, KINDS, palette, summary
from sonare.automation.dialogs_view import inputs_sheet, rename_dialog
from sonare.automation.flow import flow
from sonare.automation.props_view import properties
from sonare.automation.running import running
from sonare.automation.runs_view import run_bar, summary_dialog
from sonare.automation.state import ZOOM_MAX, ZOOM_MIN, ZOOM_STEP, AutomationState
from sonare.i18n import t

if TYPE_CHECKING:
    from ardor.components.overlay import MenuEntry

    from sonare.automation.model import Script
    from sonare.automation.store import StepView

S = AutomationState


def editor(a: AutomationState, sc: Script):
    with Column(gap=0, cls='scr-editor', key='scr-editor'):
        yield from toolbar(a, sc)
        with Row(gap=0, align='stretch', cls='scr-body'):
            yield from step_palette(a)
            with Column(gap=0, grow=True, cls='scr-center'):
                with Column(gap=0, grow=True, cls='scr-canvas', key='scr-canvas'):
                    yield flow(sc, a.selected, results(a, sc), a.zoom)
                yield from canvas_bar(a)
            index = next((i for i, s in enumerate(sc.steps) if s.id == a.selected), None)
            if index is not None:
                yield from properties(a, sc, index)
        yield from run_bar(a, sc)
    if a.dialog == 'rename':
        yield from rename_dialog(a)
    elif a.dialog == 'inputs':
        yield from inputs_sheet(a, sc)
    elif a.dialog == 'summary':
        yield from summary_dialog(a, sc)


def results(a: AutomationState, sc: Script) -> dict[int, StepView]:
    run = (
        a.last_run(sc.id)
        if not a.shown_run
        else next((r for r in a.runs if r.id == a.shown_run), None)
    )
    return {} if run is None else {v.index: v for v in run.steps if v.status != 'pending'}


# ---------------------------------------------------------------- top bar


def toolbar(a: AutomationState, sc: Script):
    mine = a.last is not None and a.last.scenario_id == sc.id and running()
    count = len(sc.inputs)
    with Row(gap=2, align='center', wrap=True, cls='scr-toolbar'):
        yield Button(
            icon='arrow-left',
            variant='ghost',
            size='sm',
            tooltip=t('All scripts'),
            on_click=S.back,
            key='scr-back',
        )
        yield Text(t('Scripts'), size='sm', muted=True, key='scr-crumb')
        yield Icon('chevron-right', size=14, key='scr-crumb-sep')
        yield DropdownMenu(sc.name, trigger_icon='scroll-text', items=picker(a), key='scr-pick')
        yield Select(
            sc.account,
            [('', t('Home account')), *a.accounts],
            size='sm',
            width='12rem',
            css={'flex': 'none'},
            on_change=S.set_field,
            value='account',
            key='scr-account',
        )
        yield Button(
            summary(sc.trigger) or t('manual'),
            icon='zap',
            variant='ghost',
            size='sm',
            tooltip=t('Trigger: when the script runs'),
            on_click=S.select,
            value=sc.trigger.id,
            key='scr-trigger',
        )
        yield Button(
            t('Inputs'),
            icon='text-cursor-input',
            variant='ghost',
            size='sm',
            tooltip=t('Inputs: what the script asks when it runs'),
            on_click=S.show_dialog,
            value='inputs',
            key='scr-inputs',
        )
        if count:
            yield Badge(str(count), tone='secondary')
        yield Switch(
            sc.active,
            t('Active', ctx='masc'),
            on_change=S.set_field,
            value='active',
            key='scr-active',
        )
        yield Spacer()
        yield Toggle(
            sc.pinned,
            icon='pin',
            on_change=S.toggle_pin,
            value=sc.id,
            tooltip=t('Pinned to Home') if sc.pinned else t('Pin to Home'),
            key='scr-pin',
        )
        yield DropdownMenu(trigger_icon='ellipsis', align='end', items=more(sc), key='scr-more')
        if mine:
            yield Button(
                t('Stop'),
                icon='square',
                variant='destructive',
                size='sm',
                on_click=S.cancel,
                key='scr-cancel',
            )
        else:
            yield Button(
                t('Run'),
                icon='play',
                variant='primary',
                size='sm',
                disabled=running(),
                on_click=S.request_run,
                value=sc.id,
                key='scr-run',
            )


def picker(a: AutomationState) -> list[MenuEntry]:
    items: list[MenuEntry] = [
        MenuItem(t('All scripts'), S.back, icon='list'),
        MenuSeparator(),
        MenuLabel(t('Scripts')),
    ]
    for sc in a.scripts:
        run = a.last_run(sc.id)
        mark = (
            'check'
            if sc.id == a.current
            else 'circle-check'
            if run is not None and run.ok is True
            else 'scroll-text'
        )
        items.append(MenuItem(sc.name, S.open, sc.id, icon=mark))
    items += [MenuSeparator(), MenuItem(t('New script…'), S.open_new, icon='plus')]
    return items


def more(sc: Script) -> list[MenuEntry]:
    return [
        MenuItem(t('New script…'), S.open_new, icon='plus'),
        MenuItem(t('Rename…'), S.open_rename, icon='pencil'),
        MenuItem(t('Inputs…'), S.show_dialog, 'inputs', icon='text-cursor-input'),
        MenuItem(
            t('Remove from Home') if sc.pinned else t('Pin to Home'),
            S.toggle_pin,
            sc.id,
            icon='pin-off' if sc.pinned else 'pin',
        ),
        MenuItem(t('Duplicate script'), S.duplicate_script, sc.id, icon='files'),
        MenuItem(t('Copy as JSON'), S.copy_json, icon='copy'),
        MenuItem(t('Export JSON…'), S.ask_export, icon='download'),
        MenuSeparator(),
        MenuItem(t('Delete script…'), S.ask_delete, sc.id, icon='trash', destructive=True),
    ]


# ---------------------------------------------------------------- palette and flow bars


def step_palette(a: AutomationState):
    with Column(gap=2, width='260px', pad=3, cls='scr-palette'):
        yield Input(
            a.search,
            placeholder=t('Search step…'),
            icon='search',
            type='search',
            key='scr-pal-search',
        )
        with Column(gap=1, grow=True, cls='scr-pal-list'):
            groups = palette(a.search.value)
            for group, kinds in groups:
                yield Text(GROUP_NAMES[group], size='xs', muted=True)
                for kind in kinds:
                    spec = KINDS[kind]
                    yield Item(
                        title=spec.label,
                        description=spec.help,
                        icon=spec.icon,
                        size='sm',
                        on_click=S.add,
                        value=kind,
                        key=f'pal-{kind}',
                    )
            if not groups:
                yield Text(t('No step with that name.'), size='sm', muted=True)
        yield Text(
            t('Click a step: it goes after the selected step (or at the end).'),
            size='xs',
            muted=True,
        )


def canvas_bar(a: AutomationState):
    dirty = a.dirty()
    with Row(gap=2, align='center', wrap=True, cls='scr-canvas-bar'):
        with Row(gap=0, align='center'):
            yield Button(
                icon='undo-2', variant='ghost', size='sm', tooltip=t('Undo'),
                disabled=not a.past, on_click=S.undo, key='scr-undo',
            )  # fmt: skip
            yield Button(
                icon='redo-2', variant='ghost', size='sm', tooltip=t('Redo'),
                disabled=not a.ahead, on_click=S.redo, key='scr-redo',
            )  # fmt: skip
            yield Button(
                icon='zoom-out', variant='ghost', size='sm', tooltip=t('Zoom out'),
                disabled=a.zoom <= ZOOM_MIN, on_click=S.zoom_by, value=-ZOOM_STEP,
                key='scr-zoom-out',
            )  # fmt: skip
            yield Text(f'{round(a.zoom * 100)} %', size='xs', mono=True, muted=True, key='scr-zoom')
            yield Button(
                icon='zoom-in', variant='ghost', size='sm', tooltip=t('Zoom in'),
                disabled=a.zoom >= ZOOM_MAX, on_click=S.zoom_by, value=ZOOM_STEP,
                key='scr-zoom-in',
            )  # fmt: skip
            yield Button(
                icon='maximize', variant='ghost', size='sm', tooltip=t('Actual size'),
                disabled=a.zoom == 1.0, on_click=S.zoom_by, value=0.0, key='scr-zoom-fit',
            )  # fmt: skip
        yield Spacer()
        with Row(cls='scr-wide'):
            yield Text(
                t('Unsaved changes') if dirty else t('All saved'), size='xs', muted=True,
                key='scr-state',
            )  # fmt: skip
        yield Button(
            icon='undo', variant='ghost', size='sm', disabled=not dirty,
            tooltip=t('Discard changes'), on_click=S.discard, key='scr-discard',
        )  # fmt: skip
        yield Button(
            t('Save'), icon='save', variant='primary', size='sm', disabled=not dirty,
            on_click=S.save, key='scr-save',
        )  # fmt: skip
