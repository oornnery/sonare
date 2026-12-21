"""Runs a script in the engine loop, with the public simple-phone API.

`execute` is a coroutine: the UI hands it to `rt().engine.run(...)` and follows progress
through the `Live.notes` queue, safe across threads (step notes and call rows). The calls the
run opens are always hung up at the end, pass or fail, on error, limit or cancellation; a
second cancellation does not interrupt that cleanup.
"""

from __future__ import annotations

import asyncio
import queue
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from simple_phone import PhoneError

from sonare.automation import actions, watch
from sonare.automation.catalog import KINDS, summary
from sonare.automation.check import param_problem
from sonare.automation.context import MAX_JUMPS, Ctx, Note, Pace, Run, StepError
from sonare.automation.model import MAX_LOOP, Script, block_ends, split_list
from sonare.automation.model import resolve as fill
from sonare.automation.summary import CallRow
from sonare.i18n import t
from sonare.settings.prefs import Prefs

__all__ = ['Live', 'Note', 'execute']

if TYPE_CHECKING:
    from collections.abc import Callable
    from concurrent.futures import Future


@dataclass
class Live:
    """The run in progress, seen from both threads."""

    script: Script
    notes: queue.SimpleQueue[Note | CallRow] = field(default_factory=queue.SimpleQueue)
    started: float = field(default_factory=time.time)
    cancelled: bool = False
    prefs: Prefs = field(default_factory=Prefs)  # the voice and model for Speak and Listen
    chain: int = 0  # how many "After" triggers led to this run
    task: asyncio.Task[Any] | None = None
    loop: asyncio.AbstractEventLoop | None = None
    future: Future[bool] | None = None  # the one from `engine.run`
    mark: Callable[[str], None] = lambda _ref: None  # notes the dialed call (ref) in the history

    def cancel(self) -> None:
        """Requests cancellation (any thread), once only: a second click must not
        cancel the cleanup the first one started."""
        if self.cancelled:
            return
        self.cancelled = True
        if self.loop is not None and self.task is not None:
            self.loop.call_soon_threadsafe(self.task.cancel)


async def execute(
    phone_of: Callable[[str], Any], script: Script, patterns: tuple[str, ...], live: Live,
    variables: dict[str, str], account: str, incoming_ref: str = '',
) -> bool:  # fmt: skip
    """Runs the script. `phone_of(account)` returns the `AsyncPhone` (`engine.phone`); `account`
    is the
    default account (already resolved on the UI thread); `variables`, the resolved inputs."""
    live.loop, live.task = asyncio.get_running_loop(), asyncio.current_task()
    steps = tuple(s for s in script.steps if s.enabled)
    origin = tuple(i for i, s in enumerate(script.steps) if s.enabled)
    run = Run(phone_of, script, patterns, live, account, steps, origin, block_ends(steps))
    retries = 0 if incoming_ref else int(script.trigger.get('retries') or 0)
    started = time.monotonic()
    ok, reason = False, t('Cancelled')
    try:
        if live.cancelled:
            raise asyncio.CancelledError
        async with asyncio.timeout(script.max_seconds):
            for attempt in range(retries + 1):
                if attempt:
                    run.note(
                        -1,
                        'reset',
                        t(
                            'Retrying ({attempt}/{retries}) after the failure',
                            attempt=attempt,
                            retries=retries,
                        ),
                    )
                ok, reason = await _attempt(run, variables, incoming_ref)
                if ok:
                    break
    except TimeoutError:
        ok, reason = False, t('Went past the maximum duration of {s} s', s=script.max_seconds)
    except asyncio.CancelledError:
        ok = False  # the top task of the run: the result is the final note, not the exception
    finally:
        await _cleanup_shielded(run)
        run.note(-1, 'passed' if ok else 'failed', reason, time.monotonic() - started)
    return ok


async def _attempt(run: Run, variables: dict[str, str], incoming_ref: str) -> tuple[bool, str]:
    ctx = Ctx(run, dict(variables), account=run.account)
    run.passed = 0
    try:
        if incoming_ref:
            _adopt_incoming(ctx, incoming_ref)
        await _steps(ctx, 0, len(run.steps))
    except StepError as exc:
        await run.hangup_all()
        return False, str(exc)
    return True, t('{n} steps ok', n=run.passed)


def _adopt_incoming(ctx: Ctx, ref: str) -> None:
    call = watch.CALLS.pop(ref, None)
    if call is None:
        raise StepError(t('The incoming call was not found (the trigger did not see it arrive)'))
    ctx.run.take_slot()
    ctx.call, ctx.account = call, call.phone.account_id
    ctx.number = str(call.remote_uri or '')
    ctx.run.opened.append(call)
    ctx.row = ctx.run.add_row(CallRow(len(ctx.run.rows) + 1, ctx.number, ctx.account))


async def _cleanup_shielded(run: Run) -> None:
    task = asyncio.ensure_future(run.cleanup())
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            continue  # a new cancellation: cleanup runs to the end


async def _steps(ctx: Ctx, start: int, stop: int) -> None:
    run = ctx.run
    labels = {s.label: i for i, s in enumerate(run.steps) if s.label}
    index = start
    while index < stop:
        step = run.steps[index]
        if step.kind == 'end':
            run.note(index, 'passed', '', iteration=ctx.iteration)
            index += 1
            continue
        if step.kind in {'for_each', 'if', 'repeat'}:
            end = run.ends.get(index, stop)
            await _block(ctx, index, end)
            index = end + 1
            continue
        await _do_step(ctx, index)
        if step.kind == 'number' and not ctx.iteration and len(ctx.numbers) > 1:
            await _per_number(ctx, index + 1, stop)
            return
        if ctx.goto is not None:
            index = _jump(ctx, labels, start, stop)
            continue
        index += 1


def _jump(ctx: Ctx, labels: dict[str, int], start: int, stop: int) -> int:
    target, ctx.goto = ctx.goto or '', None
    if target not in labels:
        raise StepError(t('label {target} does not exist', target=target))
    if not start <= labels[target] < stop:
        raise StepError(t('label {target} is outside this block', target=target))
    ctx.run.jumps += 1
    if ctx.run.jumps > MAX_JUMPS:
        raise StepError(t('more than {max} jumps: loop with no exit?', max=MAX_JUMPS))
    return labels[target]


async def _per_number(ctx: Ctx, start: int, stop: int) -> None:
    numbers = list(ctx.numbers)
    for turn, number in enumerate(numbers, 1):
        ctx.number, ctx.iteration = number, turn
        await _steps(ctx, start, stop)
        await ctx.hangup()


async def _block(ctx: Ctx, index: int, end: int) -> None:
    run, step = ctx.run, ctx.run.steps[index]
    run.note(index, 'running', KINDS[step.kind].label, iteration=ctx.iteration)
    started = time.monotonic()
    try:
        values = _values(ctx, index)
        if step.kind == 'if':
            hit = actions.condition(values)
            run.note(index, 'passed', t('true') if hit else t('false: skipped the block'),
                     time.monotonic() - started, ctx.iteration)  # fmt: skip
            if hit:
                await _steps(ctx, index + 1, end)
            else:
                for skipped in range(index + 1, min(end + 1, len(run.steps))):
                    run.note(skipped, 'skipped', t('skipped'), iteration=ctx.iteration)
            return
        detail = await _loop(ctx, index, end, values)
    except StepError as exc:
        run.note(index, 'failed', str(exc), time.monotonic() - started, ctx.iteration)
        raise
    run.note(index, 'passed', detail, time.monotonic() - started, ctx.iteration)
    run.passed += 1


async def _loop(ctx: Ctx, index: int, end: int, values: dict[str, str]) -> str:
    step = ctx.run.steps[index]
    if step.kind == 'repeat':
        items = [str(n) for n in range(1, _count(values['times'], t('Times')) + 1)]
    else:
        items = split_list(values['value'])
    if len(items) > MAX_LOOP:
        raise StepError(t('{n} items: the limit is {max}', n=len(items), max=MAX_LOOP))
    parallel = _count(values['parallel'], t('In parallel')) or 1
    pace = Pace(float(values['cps'].replace(',', '.') or 0))
    failures: list[str] = []
    gate = asyncio.Semaphore(parallel)

    async def one(turn: int, item: str) -> None:
        async with gate:
            await pace.wait()
            branch = ctx if parallel == 1 else ctx.fork()
            branch.vars = {**ctx.vars, values['var']: item}
            if step.kind == 'for_each' and values['dial'] == '1':
                branch.number = item
            branch.iteration = turn
            try:
                await _steps(branch, index + 1, end)
            except StepError as exc:
                if parallel == 1 and values['keep_going'] != '1':
                    raise
                failures.append(f'#{turn} {item}: {exc}')
            finally:
                await branch.hangup()

    if parallel == 1:
        for turn, item in enumerate(items, 1):
            await one(turn, item)
    else:
        await asyncio.gather(*(one(t, item) for t, item in enumerate(items, 1)))
    if failures:
        raise StepError(
            t('{failed} of {total} failed', failed=len(failures), total=len(items))
            + ' · '
            + '; '.join(failures[:3])
        )
    noun = t('iterations') if step.kind == 'repeat' else t('items')
    return t('{count} {noun} ok', count=len(items), noun=noun)


def _count(text: str, label: str) -> int:
    try:
        return max(0, int(float(text.replace(',', '.'))))
    except ValueError:
        raise StepError(t('{label}: {text!r} is not a number', label=label, text=text)) from None


def _values(ctx: Ctx, index: int) -> dict[str, str]:
    """The parameters with variables resolved, checked again after resolving."""
    step = ctx.run.steps[index]
    known = {'number': ctx.number, 'numero': ctx.number, **ctx.vars}
    values = {}
    for param in KINDS[step.kind].params:
        value = fill(step.get(param.name), known)
        problem = param_problem(step, param, value, None)
        if problem is None and '${' in value:
            name = value[value.index('${') :][:40]
            problem = t('variable {name} not defined', name=name)
        if problem is not None:
            raise StepError(f'{param.label}: {problem}')
        values[param.name] = value
    return values


async def _do_step(ctx: Ctx, index: int) -> None:
    run, step = ctx.run, ctx.run.steps[index]
    label = KINDS[step.kind].label
    run.note(index, 'running', label, iteration=ctx.iteration)
    started = time.monotonic()
    try:
        values = _values(ctx, index)
        act = actions.ACTIONS.get(step.kind)
        detail = await act(ctx, values) if act is not None else summary(step)
    except (StepError, PhoneError, OSError, ValueError, TimeoutError) as exc:
        text = str(exc) or type(exc).__name__
        ctx.failed = True
        run.note(index, 'failed', text, time.monotonic() - started, ctx.iteration)
        raise StepError(f'{label}: {text}') from None
    run.note(index, 'passed', detail, time.monotonic() - started, ctx.iteration)
    run.passed += 1
