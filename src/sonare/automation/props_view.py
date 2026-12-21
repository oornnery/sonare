"""The properties of the selected step, in the panel to the right of the flow."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ardor import (
    Button,
    Column,
    Icon,
    Input,
    Number,
    Row,
    Select,
    Separator,
    Spacer,
    Switch,
    Text,
    TextArea,
)

from sonare.automation.catalog import KINDS
from sonare.automation.model import MAX_CALLS, MAX_SECONDS
from sonare.automation.state import AutomationState
from sonare.i18n import t
from sonare.voice import missing

if TYPE_CHECKING:
    from sonare.automation.catalog import Param
    from sonare.automation.model import Script, Step

S = AutomationState


# ---------------------------------------------------------------- properties


def properties(a: AutomationState, sc: Script, index: int):
    step = sc.steps[index]
    spec = KINDS[step.kind]
    errors = {p.param: p.text.split(': ', 1)[-1] for p in a.problems if p.index == index}
    with Column(gap=3, width='330px', pad=4, cls='scr-props', key=f'props-{step.id}'):
        with Row(gap=2, align='center'):
            yield Icon(spec.icon, size=16)
            yield Text(
                f'{spec.label} · #{step.label}' if step.label else spec.label,
                weight='semibold',
                grow=True,
            )
            yield Button(
                icon='x',
                variant='ghost',
                size='sm',
                tooltip=t('Close'),
                on_click=S.select,
                value=step.id,
                key='props-close',
            )
        yield Text(spec.help, size='sm', muted=True)
        if message := missing(step.kind):
            yield Text(message, size='sm', css={'color': 'var(--destructive)'}, key='voice-missing')
        other = [str(p) for p in a.problems if p.index == index and not p.param]
        if other:
            yield Text(' · '.join(other), size='xs', css={'color': 'var(--destructive)'})
        if step.kind != 'trigger':
            yield Input(
                step.label,
                label=t('Label'),
                placeholder=t('optional, e.g.: inicio'),
                description=t('Step name that Menu and Go to jump to.'),
                on_change=S.set_label,
                debounce=400,
                key=f'p-{step.id}-label',
            )
            yield Switch(
                step.enabled,
                t('On'),
                on_change=S.toggle_enabled,
                description=t('Off: the step is skipped when running.'),
                key=f'p-{step.id}-enabled',
            )
        for param in spec.params:
            if not param.when or step.get('mode') in param.when:
                yield param_field(a, sc, step, param, errors.get(param.name))
        if step.kind == 'trigger':
            yield from limits(sc)
        else:
            yield from step_actions(index, len(sc.steps))


def limits(sc: Script):
    yield Separator()
    yield Text(t('Run limits'), weight='medium', size='sm')
    yield Number(
        sc.max_seconds,
        label=t('Maximum duration (s)'),
        min=10,
        max=MAX_SECONDS,
        on_change=S.set_field,
        value='max_seconds',
        key='scr-max-seconds',
    )
    yield Number(
        sc.max_calls,
        label=t('Calls per run'),
        min=1,
        max=MAX_CALLS,
        on_change=S.set_field,
        value='max_calls',
        key='scr-max-calls',
    )
    yield Text(
        t(
            'Always apply, for any trigger. Destinations outside the authorized '
            'list are never dialed.'
        ),
        size='xs',
        muted=True,
    )


def step_actions(index: int, total: int):
    with Row(gap=1):
        yield Button(
            icon='arrow-up',
            variant='ghost',
            size='sm',
            tooltip=t('Move up'),
            disabled=index <= 1,
            on_click=S.move,
            value=-1,
            key='step-up',
        )
        yield Button(
            icon='arrow-down',
            variant='ghost',
            size='sm',
            tooltip=t('Move down'),
            disabled=index >= total - 1,
            on_click=S.move,
            value=1,
            key='step-down',
        )
        yield Button(
            icon='copy',
            variant='ghost',
            size='sm',
            tooltip=t('Duplicate'),
            on_click=S.duplicate,
            key='step-duplicate',
        )
        yield Spacer()
        yield Button(
            t('Remove'),
            icon='trash-2',
            variant='ghost',
            size='sm',
            on_click=S.remove,
            key='step-remove',
        )


def _help(sc: Script, step: Step, p: Param) -> str:
    text = p.help
    if (step.kind, p.name) in {
        ('goto', 'target'),
        ('menu', 'fallback'),
        ('menu', 'options'),
        ('listen', 'miss'),
    }:
        labels = sorted({s.label for s in sc.steps if s.label and s.id != step.id})
        more_ = (
            t('Labels in the flow: {labels}.', labels=', '.join(labels))
            if labels
            else t('No step has a label yet.')
        )
        text = f'{text} {more_}'.strip()
    return text


def param_field(a: AutomationState, sc: Script, step: Step, p: Param, error: str | None):
    value, key = step.get(p.name), f'p-{step.id}-{p.name}'
    common: dict[str, Any] = {
        'label': p.label,
        'on_change': S.set_param,
        'value': p.name,
        'key': key,
    }
    help_ = _help(sc, step, p) or None
    if p.kind == 'choice':
        return Select(value, list(p.choices), size='sm', error=error, description=help_, **common)
    if p.kind in {'account', 'account_any'}:
        empty = t('Any account') if p.kind == 'account_any' else t('Script account')
        options = [('', empty), *a.accounts]
        if value and value not in {o[0] for o in options}:
            options.append((value, t('{value} (not in the configuration)', value=value)))
        return Select(value, options, size='sm', error=error, description=help_, **common)
    if p.kind == 'bool':
        return Switch(
            value == '1', p.label, description=help_, on_change=S.set_param, value=p.name, key=key
        )
    if p.kind == 'wav':
        return wav_field(step, p, error, help_)
    if p.kind == 'multiline':
        return TextArea(value, rows=3, debounce=400, error=error, description=help_, **common)
    return Input(value, debounce=400, error=error, description=help_, **common)


def wav_field(step: Step, p: Param, error: str | None, help_: str | None):
    value = step.get(p.name)
    name = value.replace('\\', '/').rsplit('/', 1)[-1]
    row = Row(
        Input(
            name,
            readonly=True,
            placeholder=t('no file'),
            error=error,
            grow=True,
            key=f'p-{step.id}-{p.name}',
        ),
        Button(
            t('Choose'),
            icon='folder-open',
            variant='outline',
            size='sm',
            on_click=S.ask_wav,
            value=p.name,
            key=f'p-{step.id}-{p.name}-pick',
        ),
        gap=2,
        align='center',
    )
    hint = Text(help_ or t('The file is always chosen here.'), size='xs', muted=True)
    return Column(Text(p.label, size='sm', weight='medium'), row, hint, gap=1)
