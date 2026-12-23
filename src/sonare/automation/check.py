"""Script validation and JSON. Pure functions, no engine or UI."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from sonare.automation.catalog import KINDS, Param
from sonare.automation.model import (
    FORMAT,
    INPUT_KINDS,
    LABEL,
    MAX_CALLS,
    MAX_CPS,
    MAX_IMPORT_BYTES,
    MAX_IMPORT_DEPTH,
    MAX_INPUTS,
    MAX_INTERVAL,
    MAX_LOOP,
    MAX_PARALLEL,
    MAX_RETRIES,
    MAX_SECONDS,
    MAX_STEPS,
    MAX_TEXT,
    NAME,
    TRIGGER_MODES,
    VARIABLE,
    Ask,
    Problem,
    Script,
    Step,
    cron_matches,
)
from sonare.fmt import plain
from sonare.i18n import t

MIN_SECONDS = 10
DTMF = frozenset('0123456789*#ABCD')
CODE = (100, 699)
WAIT = (0, MAX_SECONDS)
RANGES: dict[str, tuple[float, float]] = {
    'expect': CODE, 'code': CODE, 'seconds': WAIT, 'timeout': WAIT, 'delay': WAIT,
    'times': (0, MAX_LOOP), 'parallel': (1, MAX_PARALLEL), 'cps': (0, MAX_CPS),
    'min_mos': (1, 5), 'max_loss': (0, 100), 'digits': (1, 32), 'min_ms': (0, 60_000),
    'level': (0, 32_767), 'every': (1, MAX_INTERVAL),
}  # fmt: skip
RETRIES = {'trigger': (0, MAX_RETRIES), 'menu': (1, 10)}
LIMITS = {('listen', 'timeout'): (1, 60)}  # the Listen window: one minute at most
NAMED = {
    ('set_var', 'name'), ('for_each', 'var'), ('repeat', 'var'), ('menu', 'save_as'),
    ('listen', 'save_as'),
}  # fmt: skip


def validate(script: Script, accounts: set[str] | None = None) -> tuple[Problem, ...]:
    """The script errors, step by step. `accounts=None` does not check that the accounts exist
    (a file from another machine)."""
    problems: list[Problem] = list(_script_problems(script))
    labels = [s.label for s in script.steps if s.label]
    open_blocks = 0
    for index, step in enumerate(script.steps):
        spec = KINDS.get(step.kind)
        if spec is None:
            text = t('Unknown step type: {kind}', kind=step.kind[:40])
            problems.append(Problem(index, text))
            continue
        if step.kind == 'trigger' and index:
            problems.append(Problem(index, t('The trigger can only be the first step')))
        if step.label and (not LABEL.fullmatch(step.label) or labels.count(step.label) > 1):
            text = t('Invalid or repeated label: {label}', label=step.label[:32])
            problems.append(Problem(index, text))
        open_blocks += 1 if step.kind in {'for_each', 'if', 'repeat'} else 0
        if step.kind == 'end':
            if not open_blocks:
                problems.append(Problem(index, t('End of block without an open block')))
            open_blocks = max(0, open_blocks - 1)
        for param in spec.params:
            text = param_problem(step, param, step.get(param.name), accounts)
            if text is not None:
                problems.append(Problem(index, f'{param.label}: {text}', param.name))
        problems += (Problem(index, msg) for msg in _jump_problems(step, set(labels)))
    return tuple(problems)


def _script_problems(s: Script):
    if not s.name.strip():
        yield Problem(-1, t('Give the script a name'))
    if len(s.name) > 80 or len(s.description) > MAX_TEXT:
        yield Problem(-1, t('Name or description too long'))
    if not s.steps or s.steps[0].kind != 'trigger':
        yield Problem(-1, t('The first step must be the Trigger'))
    if len(s.steps) > MAX_STEPS:
        yield Problem(-1, t('Too many steps (up to {max})', max=MAX_STEPS))
    if not MIN_SECONDS <= s.max_seconds <= MAX_SECONDS:
        yield Problem(
            -1, t('Maximum duration goes from {low} to {high} s', low=MIN_SECONDS, high=MAX_SECONDS)
        )
    if not 1 <= s.max_calls <= MAX_CALLS:
        yield Problem(-1, t('The call limit goes from 1 to {max}', max=MAX_CALLS))
    yield from _input_problems(s.inputs)


def _input_problems(inputs: tuple[Ask, ...]):
    if len(inputs) > MAX_INPUTS:
        yield Problem(-1, t('Too many inputs (up to {max})', max=MAX_INPUTS))
    names = [a.name for a in inputs]
    for ask in inputs:
        title = ask.label or ask.name or t('unnamed')
        if not NAME.fullmatch(ask.name) or names.count(ask.name) > 1:
            yield Problem(-1, t('Input {title}: invalid or repeated name', title=title))
        if ask.kind not in dict(INPUT_KINDS) or len(ask.label) > 80 or len(ask.default) > MAX_TEXT:
            yield Problem(-1, t('Input {title}: invalid type or text', title=title))


def param_problem(step: Step, p: Param, raw: str, accounts: set[str] | None) -> str | None:  # noqa: C901
    """The error of a value (typed, or already resolved at run time), or None."""
    if len(raw) > MAX_TEXT:
        return t('too long (up to {max} characters)', max=MAX_TEXT)
    if p.when and step.get('mode') not in p.when:
        return None  # a field of another trigger mode
    if p.kind == 'wav':
        return _wav_problem(step, raw)
    if (step.kind, p.name) in NAMED:
        optional = not raw and p.name == 'save_as'
        return None if optional or NAME.fullmatch(raw) else t('use letters, numbers and _')
    if not raw:
        return t('fill in') if p.kind == 'number' or (step.kind, p.name) in _REQUIRED else None
    if VARIABLE.search(raw):
        return None  # resolved and checked again at run time
    if p.kind == 'number':
        return _number_problem(step, p.name, raw)
    if p.kind == 'digits' and not set(raw) <= DTMF:
        return t('only 0-9, *, #, A-D')
    if p.kind == 'choice' and raw not in dict(p.choices):
        return t('invalid option')
    if p.kind in {'account', 'account_any'} and accounts is not None and raw not in accounts:
        return t('unknown account')
    if p.name == 'cron':
        return _cron_problem(raw)
    return None


_REQUIRED = frozenset({('goto', 'target'), ('transfer', 'target'), ('number', 'value')})


def _wav_problem(step: Step, raw: str) -> str | None:
    if VARIABLE.search(raw):
        return t('choose the file (does not accept a variable)')
    if not raw:
        return t('choose the file') if step.kind == 'play' else None
    return None if raw.lower().endswith('.wav') else t('must be a .wav file')


def _number_problem(step: Step, name: str, raw: str) -> str | None:
    low, high = LIMITS.get((step.kind, name)) or (
        RETRIES.get(step.kind, (0, 10)) if name == 'retries' else RANGES.get(name, (0, 1e5))
    )
    try:
        value = float(raw.replace(',', '.'))
    except ValueError:
        return t('must be a number')
    if not math.isfinite(value) or not low <= value <= high:
        return t('goes from {low} to {high}', low=plain(low), high=plain(high))
    return None


def _cron_problem(raw: str) -> str | None:
    try:
        cron_matches(raw, datetime.now())
    except ValueError as exc:
        return str(exc)
    return None


def _jump_problems(step: Step, labels: set[str]):
    targets = []
    if step.kind == 'goto':
        targets.append(step.get('target'))
    elif step.kind == 'menu':
        targets += [part.partition(':')[2].strip() for part in step.get('options').split(',')]
        targets.append(step.get('fallback'))
    elif step.kind == 'listen':
        targets.append(step.get('miss'))
    for target in targets:
        if target and target not in labels:
            yield t('the label {target} does not exist', target=target[:32])
    if step.kind == 'trigger' and step.get('mode') not in TRIGGER_MODES:
        yield t('invalid trigger mode')


# ---------------------------------------------------------------- JSON


def dump(script: Script) -> str:
    data = {
        'format': FORMAT,
        'version': 1,
        'name': script.name,
        'description': script.description,
        'account': script.account,
        'max_seconds': script.max_seconds,
        'max_calls': script.max_calls,
        'inputs': [vars(a) for a in script.inputs],
        'steps': [
            {'kind': s.kind, 'label': s.label, 'enabled': s.enabled, 'params': dict(s.params)}
            for s in script.steps
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def read_file(path: str) -> tuple[Script, int]:
    file = Path(path)
    if file.stat().st_size > MAX_IMPORT_BYTES:
        raise ValueError(t('File too large (up to {kb} KB)', kb=MAX_IMPORT_BYTES // 1024))
    return load(file.read_text(encoding='utf-8'))


def load(text: str) -> tuple[Script, int]:
    """A script from JSON, refused if it has any error. Never comes active or pinned, and
    audio files are left blank: the user picks again. Also returns how many."""
    if len(text.encode()) > MAX_IMPORT_BYTES:
        raise ValueError(t('File too large (up to {kb} KB)', kb=MAX_IMPORT_BYTES // 1024))
    if _depth(text) > MAX_IMPORT_DEPTH:
        raise ValueError(t('JSON nested too deeply'))
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            t('Invalid JSON: {msg} (line {line})', msg=exc.msg, line=exc.lineno)
        ) from None
    except RecursionError:
        raise ValueError(t('JSON nested too deeply')) from None
    if not isinstance(data, dict) or data.get('format') != FORMAT:
        raise ValueError(t('Not a Sonare script'))
    script = from_data(data)
    problems = validate(script)
    if problems:
        shown = '; '.join(str(p) for p in problems[:3])
        more = t(' (and {n} more)', n=len(problems) - 3) if len(problems) > 3 else ''
        raise ValueError(t('Script rejected: {shown}{more}', shown=shown, more=more))
    return _without_audio(script)


def _depth(text: str) -> int:
    """The deepest nesting of brackets and braces (outside strings), without building the object."""
    level = top = 0
    in_string = escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in '[{':
            level += 1
            top = max(top, level)
        elif char in ']}':
            level -= 1
    return top


def from_data(data: dict[str, Any]) -> Script:
    raw_steps, raw_inputs = data.get('steps'), data.get('inputs', [])
    if not isinstance(raw_steps, list) or len(raw_steps) > MAX_STEPS:
        raise ValueError(t('"steps" must be a list of up to {max} steps', max=MAX_STEPS))
    if not isinstance(raw_inputs, list) or len(raw_inputs) > MAX_INPUTS:
        raise ValueError(t('"inputs" must be a list of up to {max} inputs', max=MAX_INPUTS))
    return Script(
        name=_text(data.get('name', ''), 'name'),
        description=_text(data.get('description', ''), 'description'),
        account=_text(data.get('account', ''), 'account'),
        steps=tuple(_step(i, raw) for i, raw in enumerate(raw_steps)),
        inputs=tuple(_ask(raw) for raw in raw_inputs),
        max_seconds=_whole(data.get('max_seconds', 600), 'max_seconds'),
        max_calls=_whole(data.get('max_calls', 10), 'max_calls'),
    )


def _step(index: int, raw: Any) -> Step:
    where = t('Step {n}', n=index + 1)
    if not isinstance(raw, dict) or raw.get('kind') not in KINDS:
        raise ValueError(t('{where}: unknown step type', where=where))
    params = raw.get('params', {})
    if not isinstance(params, dict):
        raise ValueError(t('{where}: "params" must be an object', where=where))
    names = [p.name for p in KINDS[raw['kind']].params]
    extra = set(params) - set(names)
    if extra:
        param = sorted(map(str, extra))[0][:40]
        raise ValueError(t('{where}: unknown parameter {param}', where=where, param=param))
    defaults = {p.name: p.default for p in KINDS[raw['kind']].params}
    values = tuple((n, _text(params.get(n, defaults[n]), n)) for n in names)
    enabled = raw.get('enabled', True)
    return Step(raw['kind'], values, _text(raw.get('label', ''), 'label'), enabled is not False)


def _ask(raw: Any) -> Ask:
    if not isinstance(raw, dict):
        raise ValueError(t('Invalid input'))
    return Ask(
        name=_text(raw.get('name', ''), 'name'),
        label=_text(raw.get('label', ''), 'label'),
        kind=_text(raw.get('kind', 'text'), 'kind'),
        default=_text(raw.get('default', ''), 'default'),
        required=raw.get('required', True) is not False,
        many=raw.get('many', False) is True,
    )


def _without_audio(script: Script) -> tuple[Script, int]:
    cleared = 0
    steps = []
    for step in script.steps:
        if step.get('wav'):
            cleared += 1
            step = step.put('wav', '')
        steps.append(step)
    return replace(script, steps=tuple(steps)), cleared


def _text(value: Any, name: str) -> str:
    if isinstance(value, bool) or not isinstance(value, str | int | float):
        raise ValueError(t('"{name}" must be text or a number', name=name))
    text = str(value)
    if len(text) > MAX_TEXT:
        raise ValueError(t('"{name}" too long (up to {max} characters)', name=name, max=MAX_TEXT))
    return text


def _whole(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(t('"{name}" must be a whole number', name=name))
    return value
