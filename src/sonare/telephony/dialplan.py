"""From what the user typed or pasted to the destination the engine dials.

`normalize` cleans the text; `route` applies what the account asks: dial plan, rules, prefix and
suffix, in that order.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from sonare.telephony.models import Account, DialRule

_SCHEMES = ('tel:', 'callto:')
_PUNCTUATION = re.compile(r'[\s().\-]')
_NUMBER = re.compile(r'\+?[0-9*#]+')
_LITERALS = frozenset('0123456789*#+')
_GROUP_REF = re.compile(r'\$(\d+)')


def normalize(text: str) -> str:
    """`(11) 4002-8922` becomes `1140028922`; SIP URIs and `user@host` stay as they are.

    Raises `ValueError` when nothing dialable is left.
    """
    target = text.strip()
    for scheme in _SCHEMES:
        if target.lower().startswith(scheme):
            target = target[len(scheme) :].lstrip('/')
    if not target:
        raise ValueError(t('Type a number or a SIP URI'))
    if target.lower().startswith(('sip:', 'sips:')) or '@' in target:
        if any(c in target for c in ' \r\n<>"'):
            raise ValueError(t('Invalid SIP URI'))
        return target
    digits = _PUNCTUATION.sub('', target)
    if _NUMBER.fullmatch(digits):
        return digits
    if any(c in digits for c in '\r\n<>"; '):  # an extension may have letters, but never these
        raise ValueError(t('Invalid destination'))
    return digits


def has_host(target: str) -> bool:
    """Does the destination already say where to go (direct call), without an account's domain?"""
    return '@' in target or target.lower().startswith(('sip:', 'sips:'))


# ---------------------------------------------------------------- dial plan (MicroSIP style)


def _atom(char: str, pattern: str) -> str:
    if char in 'xX':
        return '[0-9]'
    if char in _LITERALS:
        return re.escape(char)
    raise ValueError(t('{pattern}: invalid character {char!r}', pattern=pattern, char=char))


def _klass(body: str, pattern: str) -> str:
    if not body or any(c not in _LITERALS and c != '-' for c in body):
        raise ValueError(t('{pattern}: invalid character in [{body}]', pattern=pattern, body=body))
    return '[' + ''.join(c if c == '-' else re.escape(c) for c in body) + ']'


def _compile(pattern: str) -> tuple[re.Pattern[str], list[str | None]]:
    """Each element becomes a group; `outs[i]` replaces group i (None: keep what matched)."""
    pieces: list[str] = []
    outs: list[str | None] = []
    text, i = pattern.replace(' ', ''), 0
    while i < len(text):
        char = text[i]
        if char == '<':
            end = text.find('>', i)
            if end < 0:
                raise ValueError(t('{pattern}: missing closing >', pattern=pattern))
            source, colon, target = text[i + 1 : end].partition(':')
            if not colon:
                raise ValueError(t('{pattern}: use <from:to>, like <0:+55>', pattern=pattern))
            pieces.append(''.join(_atom(c, pattern) for c in source))
            outs.append(target)
            i = end + 1
            continue
        if char == '[':
            end = text.find(']', i)
            if end < 0:
                raise ValueError(t('{pattern}: missing closing ]', pattern=pattern))
            pieces.append(_klass(text[i + 1 : end], pattern))
            i = end
        elif char == '.':
            if not pieces:
                raise ValueError(
                    t("{pattern}: '.' needs something before it to repeat", pattern=pattern)
                )
            pieces[-1] = f'(?:{pieces[-1]})*'
            i += 1
            continue
        else:
            pieces.append(_atom(char, pattern))
        outs.append(None)
        i += 1
    return re.compile(''.join(f'({p})' for p in pieces)), outs


def _patterns(plan: str) -> list[str]:
    plan = plan.strip()
    if plan.startswith('(') and plan.endswith(')'):
        plan = plan[1:-1]
    return [p for p in plan.split('|') if p.strip()]


def check_plan(plan: str) -> None:
    """Raises `ValueError`, naming the pattern, when the dial plan does not compile."""
    for pattern in _patterns(plan):
        _compile(pattern)


def apply_dialplan(plan: str, number: str) -> str:
    """The first pattern that matches the whole number rewrites it; with none, it stays as is."""
    for pattern in _patterns(plan):
        regex, outs = _compile(pattern)
        match = regex.fullmatch(number)
        if match is not None:
            return ''.join(
                out if out is not None else match.group(k + 1) for k, out in enumerate(outs)
            )
    return number


# ---------------------------------------------------------------- rules


def _rule(rule: DialRule, number: str, value: str, replacement: str) -> str:
    match rule.action:
        case 'strip_prefix':
            return number[len(value) :] if value and number.startswith(value) else number
        case 'add_prefix':
            return value + number
        case 'strip_suffix':
            return number[: -len(value)] if value and number.endswith(value) else number
        case 'add_suffix':
            return number + value
        case 'replace':
            return number.replace(value, replacement) if value else number
        case 'digits_only':
            keep = '+' if value == '+' and number.startswith('+') else ''
            return keep + re.sub(r'\D', '', number)
        case 'regex':
            return re.sub(value, _GROUP_REF.sub(r'\\g<\1>', replacement), number, count=1)
        case 'dialplan':
            return apply_dialplan(value, number)
        case _:  # 'stop' and anything else: DialRule already validated the action
            return number


def apply_rules(rules: Iterable[DialRule], number: str, expand: Callable[[str], str] = str) -> str:
    """Active rules, in order; `stop` ends. `expand` replaces the `${variables}`."""
    for rule in rules:
        if not rule.enabled:
            continue
        if rule.starts_with and not any(number.startswith(s) for s in rule.starts_with):
            continue
        if rule.action == 'stop':
            break
        number = _rule(rule, number, expand(rule.value), expand(rule.replacement))
    return number


def check_rules(rules: Iterable[DialRule]) -> None:
    for index, rule in enumerate(rules, 1):
        try:
            if rule.action == 'regex' and '${' not in rule.value:
                re.compile(rule.value)
            elif rule.action == 'dialplan':
                check_plan(rule.value)
        except re.error as exc:
            raise ValueError(
                t('Rule {index}: invalid regex ({exc})', index=index, exc=exc)
            ) from exc
        except ValueError as exc:
            raise ValueError(t('Rule {index}: {exc}', index=index, exc=exc)) from exc


def route(account: Account, number: str, expand: Callable[[str], str] = str) -> str:
    """The number as it leaves the account: dial plan, rules, prefix and suffix. URIs stay as is."""
    if has_host(number):
        return number
    number = apply_dialplan(account.dialplan, number)
    number = apply_rules(account.dial_rules, number, expand)
    return expand(account.prefix) + number + expand(account.suffix)
