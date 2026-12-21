"""The Scripts dialogs: new script, destinations, inputs, rename and ask on run."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Button,
    Checkbox,
    Column,
    Dialog,
    Grid,
    Icon,
    Input,
    Item,
    Row,
    Select,
    Separator,
    Sheet,
    Spacer,
    Switch,
    Text,
    TextArea,
)

from sonare.automation.model import INPUT_KINDS, split_list
from sonare.automation.state import AutomationState
from sonare.automation.templates import TEMPLATES
from sonare.i18n import t

if TYPE_CHECKING:
    from sonare.automation.model import Ask, Script

S = AutomationState


def template_card(tpl):
    asks = ' · '.join(i.label for i in tpl.inputs)
    return Item(
        title=tpl.label,
        description=tpl.help + (t(' — asks: {asks}', asks=asks) if asks else ''),
        icon=tpl.icon,
        variant='outline',
        size='sm',
        on_click=AutomationState.create_from,
        value=tpl.id,
        key=f'tpl-{tpl.id}',
    )


# ---------------------------------------------------------------- dialogs


def new_dialog():
    with (
        Dialog(
            open=True,
            on_change=AutomationState.close_dialog,
            title=t('New script'),
            description=t('Start blank or from a template. You can change everything later.'),
            size='lg',
            key='scr-new-dialog',
        ),
        Grid(cols=2, gap=2),
    ):
        for tpl in TEMPLATES:
            yield template_card(tpl)


def destinations_dialog(a: AutomationState):
    with Dialog(
        open=True,
        on_change=AutomationState.close_dialog,
        title=t('Authorized destinations'),
        key='scr-dest-dialog',
        description=t(
            'Call, Transfer and Call from several accounts only reach '
            'destinations in this list. * matches any sequence without crossing '
            'the @: 10*, *@pbx.example.com, bob@10.0.0.5:*.'
        ),
    ):
        with Row(gap=2, align='center'):
            yield Input(
                a.pattern,
                placeholder=t('10* or *@pbx.example.com'),
                key='auto-pattern',
                grow=True,
                on_submit=AutomationState.add_destination,
            )
            yield Button(
                t('Authorize'),
                icon='plus',
                size='sm',
                key='auto-add-pattern',
                on_click=AutomationState.add_destination,
            )
        if not a.destinations:
            yield Text(
                t('No destinations: steps that dial fail before dialing.'),
                size='sm',
                muted=True,
            )
        for pattern in a.destinations:
            with Row(gap=2, align='center', key=f'pattern-{pattern}'):
                yield Icon('shield-check', size=14)
                yield Text(pattern, mono=True, size='sm', grow=True)
                yield Button(
                    icon='x',
                    variant='ghost',
                    size='sm',
                    tooltip=t('Remove'),
                    on_click=AutomationState.remove_destination,
                    value=pattern,
                    key=f'unpattern-{pattern}',
                )


def ask_dialog(a: AutomationState):
    script = a.find(a.ask_id)
    if script is None:
        return
    answers = dict(a.answers)
    with Dialog(
        open=True,
        on_change=AutomationState.close_dialog,
        title=script.name,
        description=t('Fill in to run.'),
        key='scr-ask',
    ):
        if a.ask_error:
            yield Alert(a.ask_error, tone='destructive')
        for ask in script.inputs:
            yield from ask_field(a, ask, answers.get(ask.name, ''))
        with Row(justify='end', gap=2):
            yield Button(t('Cancel'), variant='outline', on_click=AutomationState.close_dialog)
            yield Button(
                t('Run'),
                icon='play',
                variant='primary',
                key='scr-ask-run',
                on_click=AutomationState.confirm_ask,
            )


def ask_field(a: AutomationState, ask, value: str):
    label = ask.label or ask.name
    label = label if ask.required else t('{label} (optional)', label=label)
    hint = (
        t('Empty: {default}', default=ask.default)
        if ask.default and ask.kind != 'accounts'
        else None
    )
    key, handler = f'ask-{ask.name}', AutomationState.set_answer
    if ask.kind == 'accounts':
        chosen = set(split_list(value))
        yield Text(label, size='sm', weight='medium')
        for account_id, name in a.accounts[1:]:
            yield Checkbox(
                account_id in chosen,
                name,
                on_change=AutomationState.toggle_answer,
                value=(ask.name, account_id),
                key=f'{key}-{account_id}',
            )
        if len(a.accounts) <= 1:
            yield Text(t('No account configured.'), size='sm', muted=True)
    elif ask.kind == 'numbers' and ask.many:
        yield TextArea(
            '\n'.join(split_list(value)),
            label=label,
            description=hint,
            rows=3,
            placeholder=t('Type the numbers, one per line'),
            on_change=handler,
            value=ask.name,
            key=key,
        )
    else:
        yield Input(
            value,
            label=label,
            description=hint,
            on_change=handler,
            value=ask.name,
            placeholder=t('Type the number') if ask.kind == 'numbers' else None,
            key=key,
        )


# ---------------------------------------------------------------- editor dialogs


def rename_dialog(a: AutomationState):
    with Dialog(open=True, on_change=S.close_dialog, title=t('Rename script'), key='scr-rename'):
        yield Input(a.rename_name, label=t('Name'), key='scr-rename-name')
        yield TextArea(
            a.rename_description,
            label=t('Description'),
            rows=3,
            description=t('Optional: what this script does.'),
            key='scr-rename-desc',
        )
        with Row(justify='end', gap=2):
            yield Button(t('Cancel'), variant='outline', on_click=S.close_dialog)
            yield Button(
                t('Apply'),
                variant='primary',
                on_click=S.apply_rename,
                key='scr-rename-ok',
            )


def inputs_sheet(a: AutomationState, sc: Script):
    with Sheet(
        open=True,
        on_change=S.close_dialog,
        title=t('Inputs'),
        size='lg',
        key='scr-inputs-sheet',
        description=t(
            'When run from the button, the app asks. Use in steps as ${nome}; '
            'automatic triggers use the default.'
        ),
    ):
        if not sc.inputs:
            yield Text(t('No inputs: the script runs right away.'), size='sm', muted=True)
        for index, ask in enumerate(sc.inputs):
            yield from input_row(sc, index, ask)
        yield Button(
            t('Add input'),
            icon='plus',
            variant='outline',
            size='sm',
            on_click=S.add_input,
            key='scr-add-input',
        )


def input_row(sc: Script, index: int, ask: Ask):
    used = sum(f'${{{ask.name}}}' in str(s.params) for s in sc.steps) if ask.name else 0
    usage = (
        (
            t('${{{name}}} in {used} step(s)', name=ask.name, used=used)
            if used
            else t('${{{name}}} is not used in any step yet', name=ask.name)
        )
        if ask.name
        else t('Give it a name.')
    )
    with Column(gap=2, key=f'input-{index}'):
        with Row(gap=2):
            yield Input(
                ask.label,
                label=t('Prompt'),
                placeholder=t('e.g.: Numbers'),
                debounce=400,
                on_change=S.set_input,
                value=(index, 'label'),
                key=f'in-{index}-label',
            )
            yield Select(
                ask.kind,
                list(INPUT_KINDS),
                label=t('Type'),
                size='sm',
                on_change=S.set_input,
                value=(index, 'kind'),
                key=f'in-{index}-kind',
            )
        with Row(gap=2):
            yield Input(
                ask.name,
                label=t('Variable'),
                placeholder='numeros',
                description=usage,
                debounce=400,
                on_change=S.set_input,
                value=(index, 'name'),
                key=f'in-{index}-name',
            )
            yield Input(
                ask.default,
                label=t('Default'),
                placeholder=t('empty'),
                debounce=400,
                on_change=S.set_input,
                value=(index, 'default'),
                key=f'in-{index}-default',
            )
        with Row(gap=3, align='center'):
            if ask.kind == 'numbers':
                yield Switch(
                    ask.many,
                    t('Several numbers'),
                    on_change=S.set_input,
                    value=(index, 'many'),
                    key=f'in-{index}-many',
                )
            yield Switch(
                ask.required,
                t('Required', ctx='fem'),
                on_change=S.set_input,
                value=(index, 'required'),
                key=f'in-{index}-required',
            )
            yield Spacer()
            yield Button(
                icon='trash-2',
                variant='ghost',
                size='sm',
                tooltip=t('Remove'),
                on_click=S.remove_input,
                value=index,
                key=f'in-{index}-remove',
            )
        yield Separator()
