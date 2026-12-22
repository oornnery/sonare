"""The account editor form and the conversion between it and `Account`."""

from __future__ import annotations

import re
from uuid import uuid4

from ardor import Field, State

from sonare.i18n import t
from sonare.telephony import dialplan
from sonare.telephony.models import Account, DialRule

RULE_LABELS = {
    'strip_prefix': t('remove prefix'),
    'add_prefix': t('add prefix'),
    'strip_suffix': t('remove suffix'),
    'add_suffix': t('add suffix'),
    'replace': t('replace'),
    'digits_only': t('digits only'),
    'regex': 'regex',
    'dialplan': 'dial plan',
    'stop': t('stop'),
}


class RuleForm(State):
    action: str = 'strip_prefix'
    value: Field = Field()
    replacement: Field = Field()
    starts_with: Field = Field()
    enabled: bool = True


class AccountForm(State):
    open: bool = False
    id: str = ''  # empty: new account
    label: Field = Field()
    description: Field = Field()
    kind: str = 'register'
    enabled: bool = True
    server: Field = Field()
    port: Field = Field('5060')
    domain: Field = Field()
    proxy: Field = Field()
    user: Field = Field()
    auth_user: Field = Field()
    display_name: Field = Field()
    password: Field = Field()
    remember: bool = True
    clear_password: bool = False  # delete the stored password on save
    srtp: str = 'disabled'
    prack: str = 'off'
    session_timer: str = 'off'
    ice: bool = False
    accept_transfers: bool = True
    follow_redirects: bool = False
    amd: bool = False
    rtt: bool = False
    mwi: bool = False
    busy_if_in_call: bool = False
    dnd: bool = False
    monitor: bool = False
    auto_answer: bool = False
    auto_answer_delay: Field = Field('0')
    dtmf: str = 'rfc4733'
    ringtone: str = ''  # empty: the app one; 'none': silence; otherwise the path of a WAV
    prefix: Field = Field()
    suffix: Field = Field()
    dialplan: Field = Field()
    rules: tuple[RuleForm, ...] = ()
    probe: Field = Field()  # number to test the rules
    headers: Field = Field()
    max_calls: Field = Field('4')
    calls_per_second: Field = Field()
    keepalive: Field = Field('15')
    register_expires: Field = Field('300')
    local_port: Field = Field()
    error: str = ''
    advanced: bool = False  # the Advanced section is open


ESSENTIAL = {
    'open', 'id', 'label', 'kind', 'server', 'port', 'user', 'password', 'clear_password',
    'probe', 'error', 'advanced',
}  # fmt: skip


def changed_options(f: AccountForm) -> int:
    """How many options under Advanced differ from a new account."""
    new = AccountForm()

    def value(form: AccountForm, name: str) -> object:
        found = getattr(form, name)
        return found.value.strip() if isinstance(found, Field) else found

    names = AccountForm.__annotations__.keys() - ESSENTIAL
    return sum(value(f, name) != value(new, name) for name in names)


def rule_form(rule: DialRule) -> RuleForm:
    # each rule with its own Field: the Input finds the field by identity
    return RuleForm(
        action=rule.action,
        value=Field(rule.value),
        replacement=Field(rule.replacement),
        starts_with=Field(', '.join(rule.starts_with)),
        enabled=rule.enabled,
    )


def rule_of(form: RuleForm) -> DialRule:
    starts = tuple(s.strip() for s in form.starts_with.value.split(',') if s.strip())
    return DialRule(
        form.action, form.value.value, form.replacement.value, starts, enabled=form.enabled
    )


_SAME = (
    'kind', 'enabled', 'srtp', 'prack', 'session_timer', 'ice', 'accept_transfers',
    'follow_redirects', 'mwi', 'busy_if_in_call', 'dnd', 'monitor', 'auto_answer', 'dtmf',
    'ringtone', 'amd', 'rtt',
)  # fmt: skip
_TEXT = ('label', 'description', 'server', 'domain', 'proxy', 'user', 'auth_user', 'display_name')
_TEXT += ('prefix', 'suffix', 'dialplan')


def form_of(a: Account) -> AccountForm:
    return AccountForm(
        open=True,
        id=a.id,
        remember=a.remember_password,
        port=Field(str(a.port)),
        rules=tuple(rule_form(r) for r in a.dial_rules),
        headers=Field('\n'.join(a.headers)),
        max_calls=Field(str(a.max_calls)),
        auto_answer_delay=Field(str(a.auto_answer_delay)),
        calls_per_second=Field(f'{a.calls_per_second:g}' if a.calls_per_second else ''),
        keepalive=Field(str(a.keepalive)),
        register_expires=Field(str(a.register_expires)),
        local_port=Field(str(a.local_port) if a.local_port else ''),
        **{name: getattr(a, name) for name in _SAME},
        **{name: Field(getattr(a, name)) for name in _TEXT},
    )


def _number(field: Field, name: str, cast: type[float] = int, empty: float = 0) -> float:
    text = field.value.strip()
    if not text:
        return cast(empty)
    try:
        return cast(text.replace(',', '.'))
    except ValueError:
        raise ValueError(t('{name}: use a number', name=name)) from None


def build(f: AccountForm, base: Account | None = None) -> Account:
    """The account the form describes. Raises `ValueError` with the message for the user."""
    text = {name: getattr(f, name).value.strip() for name in _TEXT}
    if not text['label']:
        user = text['user'] or t('account')
        text['label'] = f'{user}@{text["server"]}' if text['server'] else user
    rules = tuple(rule_of(r) for r in f.rules)
    dialplan.check_plan(text['dialplan'])
    dialplan.check_rules(rules)
    lines = tuple(line.strip() for line in f.headers.value.splitlines() if line.strip())
    # what changed for Settings stays as it was, so as not to mark the account as modified
    legacy = ('transport', 'codec', 'stun', 'public_address')
    kept = {} if base is None else {name: getattr(base, name) for name in legacy}
    return Account(
        id=f.id or uuid4().hex[:8],
        remember_password=f.remember,
        port=int(_number(f.port, t('Port'), empty=5060)),
        dial_rules=rules,
        headers=lines,
        max_calls=int(_number(f.max_calls, t('Simultaneous calls'), empty=4)),
        auto_answer_delay=int(_number(f.auto_answer_delay, t('Answer after (s)'))),
        calls_per_second=float(_number(f.calls_per_second, t('Calls per second'), float)),
        keepalive=int(_number(f.keepalive, t('UDP keep alive'), empty=15)),
        register_expires=int(_number(f.register_expires, t('Registration expiry'), empty=300)),
        local_port=int(_number(f.local_port, t('Local SIP port'))),
        **{name: getattr(f, name) for name in _SAME},
        **text,
        **kept,
    )


def dirty(f: AccountForm, saved: Account | None) -> bool:
    if saved is None or f.password.value or f.clear_password:
        return True
    try:
        return build(f, saved) != saved
    except ValueError:
        return True


def preview(f: AccountForm, expand) -> str:
    """The test number as it comes out with what is in the form (before saving)."""
    number = f.probe.value.strip()
    if not number:
        return ''
    try:
        rules = tuple(rule_of(r) for r in f.rules)
        draft = Account(
            id='preview', label='', server='preview', user='preview',
            prefix=f.prefix.value.strip(), suffix=f.suffix.value.strip(),
            dialplan=f.dialplan.value.strip(), dial_rules=rules,
        )  # fmt: skip
        dialplan.check_plan(draft.dialplan)
        dialplan.check_rules(rules)
        return '→ ' + dialplan.route(draft, dialplan.normalize(number), expand)
    except (ValueError, LookupError, re.error) as exc:
        return str(exc)
