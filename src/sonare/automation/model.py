"""The script: steps, inputs, trigger, variables and allowed destinations.

Nothing here talks to the engine or the UI. Every parameter is text, as typed; validation
(`check.py`) says what is wrong, step by step. The first step is always the trigger.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, override
from uuid import uuid4

from sonare.i18n import t

if TYPE_CHECKING:
    from datetime import datetime

MAX_STEPS = 100
MAX_TEXT = 500  # characters per parameter
MAX_IMPORT_BYTES = 256 * 1024
MAX_IMPORT_DEPTH = 20  # JSON nested deeper than this is refused
MAX_SECONDS = 3600  # cap on the duration of a run
MAX_CALLS = 100  # cap on calls per run
MAX_PARALLEL = 10  # calls at the same time in a block
MAX_CPS = 10.0
MAX_RETRIES = 3
MAX_LOOP = 500  # turns of a Repeat / items of a For each
MAX_INTERVAL = 1440  # minutes
MAX_JUMPS = 200  # jumps of Go to / Menu in a run
MAX_INPUTS = 10
FORMAT = 'sonare-script'
VARIABLE = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}')
NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]{0,31}')
LABEL = re.compile(r'[A-Za-z0-9_-]{1,32}')
TRIGGER_MODES = ('manual', 'interval', 'cron', 'incoming', 'registered', 'after')
AUTOMATIC = frozenset({'interval', 'cron', 'incoming', 'registered', 'after'})
MAX_CHAIN = 5  # scripts chained by the "After" trigger, before cutting the loop
BLOCKS = frozenset({'for_each', 'if', 'repeat'})  # closed by an "end"
INPUT_KINDS = (
    ('numbers', t('Numbers')),
    ('accounts', t('Accounts')),
    ('count', t('Count')),
    ('text', t('Text')),
)


def new_id() -> str:
    return uuid4().hex[:8]


@dataclass(frozen=True)
class Step:
    kind: str
    params: tuple[tuple[str, str], ...] = ()
    label: str = ''  # the label for Menu and Go to
    enabled: bool = True
    id: str = field(default_factory=new_id)

    def get(self, name: str) -> str:
        return dict(self.params).get(name, '')

    def put(self, name: str, value: str) -> Step:
        if name not in dict(self.params):
            return replace(self, params=(*self.params, (name, value)))
        return replace(self, params=tuple((k, value if k == name else v) for k, v in self.params))


@dataclass(frozen=True)
class Ask:
    """An input: what the script asks when run from the button. Becomes `${name}` in the steps."""

    name: str = ''
    label: str = ''
    kind: str = 'numbers'  # numbers, accounts, count, text
    default: str = ''
    required: bool = True
    many: bool = False  # numbers: one per line


@dataclass(frozen=True)
class Script:
    name: str
    steps: tuple[Step, ...] = ()
    description: str = ''
    account: str = ''  # empty: the account chosen on Home
    active: bool = False  # turns on the automatic triggers; never comes enabled from a file
    pinned: bool = False  # shows on Home
    inputs: tuple[Ask, ...] = ()
    max_seconds: int = 600
    max_calls: int = 10
    id: str = field(default_factory=lambda: uuid4().hex[:12])

    @property
    def trigger(self) -> Step:
        first = self.steps[0] if self.steps else None
        return first if first is not None and first.kind == 'trigger' else Step('trigger')

    @property
    def mode(self) -> str:
        return self.trigger.get('mode') or 'manual'


@dataclass(frozen=True)
class Problem:
    index: int  # -1: the whole script
    text: str
    param: str = ''

    @override
    def __str__(self) -> str:
        if self.index < 0:
            return self.text
        return t('Step {n}: {text}', n=self.index + 1, text=self.text)


# ---------------------------------------------------------------- variables and inputs


def resolve(text: str, variables: dict[str, str]) -> str:
    """Replaces `${name}` with the value; an unknown one stays as is."""
    return VARIABLE.sub(lambda m: variables.get(m.group(1), m.group(0)), text)


def split_list(text: str) -> list[str]:
    """Items one per line, or separated by comma or semicolon."""
    return [x.strip() for x in text.replace('\n', ',').replace(';', ',').split(',') if x.strip()]


def resolve_inputs(inputs: tuple[Ask, ...], values: dict[str, str]) -> dict[str, str]:
    """The value of each input (the given one, or the default). Lists become "a, b". `ValueError` on
    the first required empty one or a count that is not an integer."""
    out: dict[str, str] = {}
    for ask in inputs:
        raw = values.get(ask.name, '').strip() or ask.default
        text = ', '.join(split_list(raw)) if ask.kind in {'numbers', 'accounts'} else raw.strip()
        title = ask.label or ask.name
        if ask.kind == 'count' and text:
            try:
                text = str(int(float(text.replace(',', '.'))))
            except ValueError:
                raise ValueError(t('{title}: use a whole number', title=title)) from None
        if not text and ask.required:
            raise ValueError(t('{title}: fill in', title=title))
        out[ask.name] = text
    return out


def var_name(label: str) -> str:
    """ "IVR numbers" becomes ivr_numbers: the `${name}` that goes with the question."""
    plain = label.lower().translate(str.maketrans('áàâãéêíóôõúüç', 'aaaaeeiooouuc'))
    name = re.sub(r'[^a-z0-9]+', '_', plain).strip('_')[:32]
    return name if not name[:1].isdigit() else f'v_{name}'[:32]


# ---------------------------------------------------------------- allowed destinations

_SAFE_TARGET = re.compile(r'[^\s;?<>"]+')


def _bare(text: str) -> str:
    text = text.strip()
    for scheme in ('sips:', 'sip:'):
        if text.lower().startswith(scheme):
            return text[len(scheme) :]
    return text


def _part(pattern: str, text: str) -> bool:
    regex = '[^@]*'.join(re.escape(piece) for piece in pattern.split('*'))
    return re.fullmatch(regex, text, re.IGNORECASE) is not None


def pattern_allows(pattern: str, target: str) -> bool:
    """`*` matches any sequence without crossing the `@`; user and host compared separately.
    A destination with `;`, `?`, a space or more than one `@` never passes."""
    if not _SAFE_TARGET.fullmatch(target.strip()):
        return False
    want, got = _bare(pattern), _bare(target)
    if want.count('@') > 1 or got.count('@') > 1 or ('@' in want) != ('@' in got):
        return False
    want_user, _, want_host = want.partition('@')
    got_user, _, got_host = got.partition('@')
    return _part(want_user, got_user) and _part(want_host, got_host)


def allowed(patterns: tuple[str, ...], target: str) -> bool:
    return any(pattern_allows(p, target) for p in patterns)


# ---------------------------------------------------------------- flow


def block_ends(steps: tuple[Step, ...]) -> dict[int, int]:
    """Each opener (For each, If, Repeat) -> the index of its block End (or len, with no End)."""
    ends: dict[int, int] = {}
    stack: list[int] = []
    for index, step in enumerate(steps):
        if step.kind in BLOCKS:
            stack.append(index)
        elif step.kind == 'end' and stack:
            ends[stack.pop()] = index
    for index in stack:
        ends[index] = len(steps)
    return ends


def depths(steps: tuple[Step, ...]) -> tuple[int, ...]:
    """How many blocks surround each step (End sits at the level of the opener)."""
    out: list[int] = []
    level = 0
    for step in steps:
        if step.kind == 'end' and level:
            level -= 1
        out.append(level)
        if step.kind in BLOCKS:
            level += 1
    return tuple(out)


def incoming_matches(trigger: Step, account_id: str, remote: str) -> bool:
    """Does the "Incoming call" trigger pick the call from `remote` on account `account_id`?"""
    account = trigger.get('on_account')
    if account and account != account_id:
        return False
    wanted = trigger.get('from').strip()
    if not wanted:
        return True
    return remote == wanted if trigger.get('match') == 'exato' else wanted in remote


def after_matches(trigger: Step, done: Script, passed: bool) -> bool:
    """Does the "After" trigger wait for `done` to end? Empty, it waits for Sonare to open."""
    wanted = trigger.get('after').strip().lower()
    if not wanted or wanted not in {done.name.lower(), done.id}:
        return False
    return passed or not trigger.get('only_passed')


# ---------------------------------------------------------------- cron


def _cron_field(spec: str, low: int, high: int) -> set[int]:
    values: set[int] = set()
    for part in spec.split(','):
        body, _, every = part.partition('/')
        step = int(every) if every else 1
        if body in {'*', ''}:
            start, end = low, high
        else:
            first, _, last = body.partition('-')
            start, end = int(first), int(last or first)
        if start < low or end > high or start > end or step < 1:
            raise ValueError(t('cron: {part} out of {low}-{high}', part=part, low=low, high=high))
        values.update(range(start, end + 1, step))
    return values


def cron_matches(expr: str, when: datetime) -> bool:
    """5 fields: minute hour day month weekday (0 or 7 = Sunday). `ValueError` if invalid."""
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(t('cron needs 5 fields: minute hour day month weekday'))
    try:
        minute, hour, day, month, weekday = (
            _cron_field(p, lo, hi)
            for p, (lo, hi) in zip(parts, ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7)), strict=True)
        )
    except ValueError as exc:
        msg = str(exc) if 'cron' in str(exc) else t('invalid cron: {expr}', expr=expr)
        raise ValueError(msg) from None
    if 7 in weekday:
        weekday.add(0)
    return (
        when.minute in minute
        and when.hour in hour
        and when.day in day
        and when.month in month
        and when.isoweekday() % 7 in weekday
    )
