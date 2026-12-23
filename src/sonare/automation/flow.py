"""The script flow drawn with HTML: cards joined by lines, one below the other, and the
blocks (For each, If, Repeat) in a dashed frame with the body indented."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import Html, raw
from ardor.icons import icon_svg

from sonare.automation.catalog import GROUP_NAMES, KINDS, summary
from sonare.automation.model import BLOCKS, block_ends
from sonare.automation.state import AutomationState
from sonare.i18n import t
from sonare.paths import ASSETS

if TYPE_CHECKING:
    from string.templatelib import Template

    from sonare.automation.model import Script, Step
    from sonare.automation.store import StepView

FLOW_CSS = (ASSETS / 'css' / 'flow.css').read_text(encoding='utf-8')
STATUS_LABEL = {
    'pending': t('queued'),
    'running': t('running'),
    'passed': t('passed'),
    'failed': t('failed'),
    'skipped': t('skipped'),
}


def icon(name: str) -> raw:
    """The Lucide icon SVG (content from Ardor itself, trusted)."""
    return raw(
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{icon_svg(name)}</svg>'
    )


def badge(status: str, iteration: int = 0) -> Template:
    text = STATUS_LABEL.get(status, status) + (f' #{iteration}' if iteration else '')
    return t'<span class={["flow-badge", f"is-{status}"]}><i></i>{text}</span>'


def flow(script: Script, selected: str, results: dict[int, StepView], zoom: float = 1.0) -> Html:
    """The whole flow. Clicking a card selects the step (opens its properties)."""
    steps = script.steps
    ends = block_ends(steps)
    body = _linked(_level(script, 0, len(steps), ends, selected, results))
    html = Html(
        t'<div class="flow" style={f"zoom: {zoom}"}><div class="flow-col">{body}</div></div>',
        key='flow',
    )
    for name, step in zip(list(html.events), steps, strict=True):  # in document order
        html.on(name, AutomationState.select, step.id)
    return html.on('reorder', AutomationState.drop_step)  # sent by assets/js/flowdrag.js


def _level(
    script: Script,
    start: int,
    stop: int,
    ends: dict[int, int],
    selected: str,
    results: dict[int, StepView],
) -> list[Template]:
    """The items of one level, without the links: cards and block frames."""
    items: list[Template] = []
    index = start
    while index < stop:
        step = script.steps[index]
        node = _node(script, index, selected, results.get(index))
        if step.kind not in BLOCKS:
            items.append(node)
            index += 1
            continue
        end = ends.get(index, len(script.steps))
        body = _level(script, index + 1, end, ends, selected, results)
        inner: list[Template] = [node]
        if body:
            inner += [LINK_IN, t'<div class="flow-body">{_linked(body)}</div>']
        if end < len(script.steps):
            closing = _node(script, end, selected, results.get(end))
            inner += [LINK_OUT if body else LINK, closing]
        spec = KINDS[step.kind]
        items.append(
            t'<div class="flow-frame"><span class="flow-frame-title">{icon(spec.icon)}'
            t'{spec.label}</span>{inner}</div>'
        )
        index = end + 1
    return items


def _elbow(x0: int, x1: int) -> Template:
    """The stepped link, from one card to another offset by 32 px (the block indent)."""
    return (
        t'<div class="flow-link is-elbow" aria-hidden="true"><svg viewBox="0 0 34 44">'
        t'<path d={f"M{x0} 3 V22 H{x1} V41"} /><circle cx={x0} cy="3" r="3" />'
        t'<circle cx={x1} cy="41" r="3" /></svg></div>'
    )


LINK = t'<div class="flow-link" aria-hidden="true"><i></i><i></i></div>'
LINK_IN = _elbow(1, 33)  # enters the block body (indented)
LINK_OUT = _elbow(33, 1)  # goes back to the block End


def _linked(items: list[Template]) -> list[Template]:
    out: list[Template] = []
    for item in items:
        if out:
            out.append(LINK)
        out.append(item)
    return out


def kind_line(script: Script, index: int) -> str:
    step = script.steps[index]
    spec = KINDS[step.kind]
    text = f'{index + 1} · {spec.label if step.label else GROUP_NAMES[spec.group]}'
    if step.kind == 'end':
        opener = next((i for i, e in block_ends(script.steps).items() if e == index), None)
        name = (
            t('no open block')
            if opener is None
            else t('closes {title}', title=_title(script.steps[opener]))
        )
        text = f'{index + 1} · {name}'
    return text + (t(' · off') if not step.enabled else '')


def _title(step: Step) -> str:
    return f'#{step.label}' if step.label else KINDS[step.kind].label


def _node(script: Script, index: int, selected: str, result: StepView | None) -> Template:
    step = script.steps[index]
    spec = KINDS[step.kind]
    status = result.status if result is not None and step.enabled else ''
    classes = [
        'flow-node',
        f'is-{step.kind}',
        step.id == selected and 'is-selected',
        status and f'is-{status}',
        not step.enabled and 'is-off',
    ]
    mark = badge(status, result.iteration) if result is not None and status else ''
    tip = ' · '.join(
        x for x in (STATUS_LABEL.get(status, ''), result.detail if result else '') if x
    )
    line = t'<div class="flow-summary">{summary(step) or "—"}</div>' if step.kind != 'end' else ''
    return (
        t'<div class={classes} onclick={AutomationState.select} title={tip or None} role="button"'
        t' data-step={step.id} draggable={"true" if index else "false"}>'
        t'<div class="flow-head"><span class="flow-icon">{icon(spec.icon)}</span>'
        t'<div class="flow-titles"><b>{_title(step)}</b><small>{kind_line(script, index)}</small>'
        t'</div>{mark}</div>{line}</div>'
    )
