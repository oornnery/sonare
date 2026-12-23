"""The step catalog: label, help, icon, palette group and the fields of each type.

Listen (STT) and Speak (TTS) are left out: they need Whisper and Piper, which are not installed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from sonare.automation.model import Step
from sonare.i18n import t

if TYPE_CHECKING:
    from collections.abc import Callable


@dataclass(frozen=True)
class Param:
    name: str
    label: str
    kind: str = 'text'  # text, number, bool, choice, account, account_any, digits, wav, multiline
    default: str = ''
    help: str = ''
    choices: tuple[tuple[str, str], ...] = ()
    when: tuple[str, ...] = ()  # trigger: the modes in which the field appears


@dataclass(frozen=True)
class Kind:
    label: str
    help: str
    icon: str
    group: str  # Trigger, Number, Call, Audio, Check, Flow
    params: tuple[Param, ...] = ()


YES, NO = '1', ''
GROUP_NAMES = {
    'Gatilho': t('Trigger'),
    'Número': t('Number'),
    'Chamada': t('Call'),
    'Áudio': t('Audio'),
    'Verificar': t('Check'),
    'Fluxo': t('Flow'),
}
MODES = (
    ('manual', t('Manual: button only')),
    ('cron', t('Cron: at fixed times')),
    ('interval', t('Interval: every N minutes')),
    ('incoming', t('Incoming call')),
    ('registered', t('Registration: when the account registers')),
    ('after', t('After: another script, or app start')),
)
AMD_RESULTS = tuple(
    (v, v) for v in ('human', 'machine', 'voicemail', 'ivr', 'sit', 'silence', 'unsure')
)
IF_OPS = (
    ('igual', t('equal')),
    ('diferente', t('different')),
    ('contém', t('contains')),
    ('maior', t('greater')),
    ('menor', t('less')),
)


def _loop(what: str, one: str, var: str) -> tuple[Param, ...]:
    return (
        Param('var', t('Variable'), default=var, help=t('Each iteration goes to ${var}')),
        Param('parallel', t('In parallel'), 'number', '1',
              t('How many {what} at once. Accepts ${{var}}', what=what)),
        Param('cps', t('Calls per second'), 'number', '0',
              t('0: no limit. Accepts ${var}')),
        Param('keep_going', t('Keep going if one {one} fails', one=one), 'bool', NO,
              t('The block only fails at the end, with the count of failures')),
    )  # fmt: skip


KINDS: dict[str, Kind] = {
    'trigger': Kind(
        t('Trigger'),
        t('When the script runs. Always the first step.'),
        'zap',
        'Gatilho',
        (
            Param('mode', t('Mode'), 'choice', 'manual', choices=MODES),
            Param(
                'cron',
                t('Cron'),
                default='*/15 8-18 * * 1-5',
                help=t('minute hour day month weekday'),
                when=('cron',),
            ),
            Param('every', t('Every (min)'), 'number', '15', when=('interval',)),
            Param(
                'from',
                t('Call from'),
                help=t('The number of the caller; empty accepts any'),
                when=('incoming',),
            ),
            Param(
                'match',
                t('Compare'),
                'choice',
                'contém',
                when=('incoming',),
                choices=(('contém', t('Contains the number')), ('exato', t('Exact number'))),
            ),
            Param(
                'on_account',
                t('On account'),
                'account_any',
                help=t('Empty: any account'),
                when=('incoming', 'registered'),
            ),
            Param(
                'after',
                t('After script'),
                help=t("The script's name; empty waits for Sonare to open"),
                when=('after',),
            ),
            Param('delay', t('Wait (s)'), 'number', '0', when=('after',)),
            Param(
                'only_passed',
                t('Only if it passed'),
                'bool',
                YES,
                t('Off, it also runs when the other script fails'),
                when=('after',),
            ),
            Param(
                'retries',
                t('If it fails, repeat'),
                'number',
                '0',
                t('Runs the script again up to N times before failing'),
            ),
        ),
    ),
    'number': Kind(
        t('Number'),
        t(
            'Sets the number to dial. With Repeat for each number, a list runs '
            'the following steps once per number.'
        ),
        'hash',
        'Número',
        (
            Param(
                'value',
                t('Number'),
                default='${number}',
                help=t('Text, ${var} or a comma-separated list'),
            ),
            Param(
                'each',
                t('Repeat for each number'),
                'bool',
                YES,
                t('Off: a list with more than one number fails'),
            ),
        ),
    ),
    'dial': Kind(
        t('Call', ctx='verb'),
        t('Dials the current number and waits for the final response.'),
        'phone-outgoing',
        'Chamada',
        (
            Param(
                'account',
                t('Account'),
                'account',
                help=t("Empty uses the script's account. Accepts ${var}"),
            ),
            Param('expect', t('Expected response'), 'number', '200', t('200 = answered')),
            Param('timeout', t('Wait (s)'), 'number', '30', t('Accepts ${var}')),
            Param(
                'headers',
                t('Headers'),
                'multiline',
                help=t('One per line, Name: value (accepts ${var})'),
            ),
        ),
    ),
    'answer': Kind(
        t('Answer'),
        t('Answers the incoming call (Incoming call trigger).'),
        'phone-incoming',
        'Chamada',
        (
            Param('code', t('Code'), 'number', '200'),
            Param('delay', t('After (s)'), 'number', '0'),
        ),
    ),
    'wait': Kind(
        t('Wait'),
        t('Pause with the call open.'),
        'clock',
        'Fluxo',
        (Param('seconds', t('Seconds'), 'number', '2', t('Accepts ${var}')),),
    ),
    'for_each': Kind(
        t('For each'),
        t(
            'Repeats the steps up to the End of block for each list item. In '
            'parallel, each item has its own call.'
        ),
        'list',
        'Fluxo',
        (
            Param(
                'value',
                t('List'),
                default='${destinos}',
                help=t('Items separated by commas, or a list variable'),
            ),
            Param(
                'dial',
                t('Dial each item'),
                'bool',
                YES,
                t('On: each item becomes ${number} and Call dials it'),
            ),
            *_loop(t('items'), t('item'), 'number'),
        ),
    ),
    'if': Kind(
        t('If'),
        t('Runs the steps up to the End of block only if the condition holds.'),
        'git-branch',
        'Fluxo',
        (
            Param('left', t('Value'), default='${opcao}', help=t('Accepts ${var}')),
            Param(
                'op',
                t('Condition'),
                'choice',
                'igual',
                t('greater and less compare numbers'),
                choices=IF_OPS,
            ),
            Param('right', t('Compare with'), default='1'),
        ),
    ),
    'repeat': Kind(
        t('Repeat'),
        t(
            'Repeats the steps up to the End of block. ${i} is the current '
            'iteration (1, 2, 3…). In parallel, each iteration has its own '
            'call.'
        ),
        'repeat',
        'Fluxo',
        (
            Param('times', t('Times'), 'number', '3', t('Accepts ${var}')),
            *_loop(t('iterations'), t('iteration'), 'i'),
        ),
    ),
    'end': Kind(
        t('End of block'),
        t('Closes the For each, If or Repeat above.'),
        'corner-down-left',
        'Fluxo',
    ),
    'set_var': Kind(
        t('Set variable'),
        t('Stores a value for the following steps, as ${name}.'),
        'variable',
        'Fluxo',
        (
            Param('name', t('Name'), default='resultado'),
            Param('value', t('Value'), help=t('Accepts ${var}')),
        ),
    ),
    'notify': Kind(
        t('Notify'),
        t('Shows a system notification. In browser mode it only goes to the run log.'),
        'bell',
        'Fluxo',
        (
            Param('title', t('Title'), default='Sonare', help=t('Accepts ${var}')),
            Param('text', t('Text'), 'multiline', '${number}', t('Accepts ${var}')),
        ),
    ),
    'webhook': Kind(
        t('Webhook'),
        t('Sends a JSON POST (script, number and text). Fails unless the answer is 2xx.'),
        'send',
        'Fluxo',
        (
            Param('url', t('URL'), default='https://', help=t('Only http:// or https://')),
            Param('text', t('Text'), 'multiline', '', t('Accepts ${var}')),
            Param(
                'secret',
                t('Secret'),
                help=t('A secret variable, like ${webhook_secret}; signs with HMAC-SHA256'),
            ),
        ),
    ),
    'say': Kind(
        t('Speak'),
        t('Speaks a text on the call with the Piper voice chosen in Settings.'),
        'volume-2',
        'Áudio',
        (Param('text', t('Text'), 'multiline', t('Hello, this is a test.'), t('Accepts ${var}')),),
    ),
    'listen': Kind(
        t('Listen'),
        t(
            'Transcribes the next thing the other side says (local Whisper) and '
            'stores it in a variable.'
        ),
        'mic',
        'Áudio',
        (
            Param('timeout', t('Wait (s)'), 'number', '10', t('1 to 60. Accepts ${var}')),
            Param(
                'contains',
                t('Must contain'),
                help=t('Empty only stores it. Ignores case and accents. Accepts ${var}'),
            ),
            Param(
                'miss',
                t('If it does not contain, go to'),
                help=t('Step label; empty fails the step'),
            ),
            Param('save_as', t('Save in'), default='fala', help=t('Variable with the heard text')),
        ),
    ),
    'hold': Kind(
        t('Hold'),
        t('Puts the call on hold and takes it off later.'),
        'pause',
        'Chamada',
        (Param('seconds', t('Seconds'), 'number', '5', t('0 keeps it on hold')),),
    ),
    'sip_request': Kind(
        'SIP INFO / MESSAGE',
        t('Sends a request within the call and checks the response.'),
        'send',
        'Chamada',
        (
            Param(
                'method',
                t('Method'),
                'choice',
                'INFO',
                choices=(('INFO', 'INFO'), ('MESSAGE', 'MESSAGE')),
            ),
            Param('content_type', 'Content-Type', default='application/dtmf-relay'),
            Param('body', t('Body'), 'multiline', 'Signal=1\nDuration=160', t('Accepts ${var}')),
            Param('expect', t('Expected response'), 'number', '200'),
        ),
    ),
    'send_dtmf': Kind(
        t('Send DTMF'),
        t('Sends digits on the call.'),
        'grid-3x3',
        'Áudio',
        (
            Param('digits', t('Digits'), 'digits', '1', t('0-9 * #, accepts ${var}')),
            Param(
                'method',
                t('Method'),
                'choice',
                'rfc4733',
                choices=(('rfc4733', 'RFC 4733'), ('info', 'SIP INFO'), ('inband', 'In-band')),
            ),
        ),
    ),
    'expect_dtmf': Kind(
        t('Wait for DTMF'),
        t('Fails if the digits received are different.'),
        'keyboard',
        'Verificar',
        (
            Param('digits', t('Expected'), 'digits', '1', t('Empty accepts anything')),
            Param('timeout', t('Wait (s)'), 'number', '10'),
            Param('finish_on', t('Ends with'), default='#'),
        ),
    ),
    'amd': Kind(
        'AMD',
        t('Classifies who answered and compares with the expected result.'),
        'bot',
        'Verificar',
        (
            Param('expect', t('Expected'), 'choice', 'human', choices=AMD_RESULTS),
            Param('timeout', t('Wait (s)'), 'number', '10'),
        ),
    ),
    'play': Kind(
        t('Play audio'),
        t('Sends a WAV (8 kHz mono) to the other side.'),
        'play',
        'Áudio',
        (Param('wav', t('WAV file'), 'wav'),),
    ),
    'quality': Kind(
        t('Quality'),
        t("Checks the call's RTP up to here."),
        'activity',
        'Verificar',
        (
            Param('min_mos', t('Minimum MOS'), 'number', '3.8', t('Accepts ${var}')),
            Param('max_loss', t('Max loss (%)'), 'number', '2', t('Accepts ${var}')),
        ),
    ),
    'hangup': Kind(
        t('Hang up'),
        t('Ends the call.'),
        'phone-off',
        'Chamada',
        (Param('expect_code', t('Expected end'), help=t('Empty accepts any end')),),
    ),
    'menu': Kind(
        t('Menu (IVR)'),
        t(
            'Plays the audio and reads the digit. Each option goes to the step '
            'with that label. Digits during the audio already count.'
        ),
        'workflow',
        'Áudio',
        (
            Param('wav', t('Audio'), 'wav', help=t('WAV 8 kHz mono. Empty plays two beeps.')),
            Param(
                'options',
                t('Options'),
                default='1:vendas, 2:suporte, 9:inicio',
                help=t('digit:label, separated by commas'),
            ),
            Param(
                'digits',
                t('Digits'),
                'number',
                '1',
                t('How many digits to read (# ends earlier)'),
            ),
            Param('timeout', t('Wait (s)'), 'number', '5', t('After the audio')),
            Param(
                'retries',
                t('Attempts'),
                'number',
                '3',
                t('Repeats the menu if no digit or an invalid option is entered'),
            ),
            Param(
                'fallback',
                t('No answer goes to'),
                help=t('Label after the attempts; empty fails the script'),
            ),
            Param('save_as', t('Save in'), default='opcao', help=t('Variable with the digit')),
        ),
    ),
    'goto': Kind(
        t('Go to'),
        t('Jumps to the step with the label (loops and menus).'),
        'corner-up-right',
        'Fluxo',
        (Param('target', t('Label'), default='inicio'),),
    ),
    'transfer': Kind(
        t('Transfer'),
        t('Blind transfer (REFER) of the call.'),
        'arrow-right-left',
        'Chamada',
        (Param('target', t('To'), help=t('Number, extension or sip:')),),
    ),
    'expect_audio': Kind(
        t('Wait for audio'),
        t('Passes when the other side talks or plays something (IVR prompt) for a minimum time.'),
        'headphones',
        'Áudio',
        (
            Param('min_ms', t('Minimum audio (ms)'), 'number', '600'),
            Param('timeout', t('Wait (s)'), 'number', '8'),
            Param('level', t('Level'), 'number', '500', t('0 to 32767')),
        ),
    ),
}
GROUPS = ('Número', 'Chamada', 'Áudio', 'Verificar', 'Fluxo')
NEEDS_CALL = frozenset(
    {'answer', 'hold', 'sip_request', 'send_dtmf', 'expect_dtmf', 'amd', 'play', 'quality',
     'hangup', 'menu', 'transfer', 'expect_audio', 'say', 'listen'}
)  # fmt: skip


def new_step(kind: str, label: str = '', **values: str) -> Step:
    """A step with the default values, replaced by the ones given."""
    params = tuple((p.name, values.get(p.name, p.default)) for p in KINDS[kind].params)
    return Step(kind, params, label)


def palette(query: str = '') -> list[tuple[str, list[str]]]:
    """The palette groups with the types that match the search (in the name or the help)."""
    needle = query.strip().lower()
    out = []
    for group in GROUPS:
        kinds = [
            k
            for k, spec in KINDS.items()
            if spec.group == group and (needle in f'{spec.label} {spec.help}'.lower())
        ]
        if kinds:
            out.append((group, kinds))
    return out


def _pace(step: Step) -> str:
    parallel, cps = step.get('parallel'), step.get('cps')
    text = ''
    if parallel and parallel != '1':
        text += t(' · {parallel} in parallel', parallel=parallel)
    if cps and cps != '0':
        text += f' · {cps} cps'
    return text


def _after_text(step: Step) -> str:
    name = step.get('after')
    text = t('after {name}', name=name) if name else t('on open')
    delay = step.get('delay')
    return text + t(' · {delay} s', delay=delay) if delay not in {'', '0'} else text


def _account_name(account_id: str) -> str:
    """The account name for the summary; the id only if it no longer exists."""
    if not account_id:
        return t('any account')
    from sonare.runtime import rt  # late: the catalog does not depend on the services to load

    try:
        accounts = rt().store.accounts()
    except RuntimeError:  # without services (catalog tests)
        return account_id
    return next((a.label for a in accounts if a.id == account_id), account_id)


def _trigger_text(step: Step) -> str:
    mode = step.get('mode') or 'manual'
    text = {
        'cron': f'cron {step.get("cron")}',
        'interval': t('every {every} min', every=step.get('every')),
        'incoming': t('call from {origin}', origin=step.get('from') or t('any number')),
        'registered': t('registration: {account}', account=_account_name(step.get('on_account'))),
        'after': _after_text(step),
    }.get(mode, t('manual'))
    retries = step.get('retries')
    if retries and retries != '0':
        text += t(' · repeats {retries}\N{MULTIPLICATION SIGN}', retries=retries)
    return text


def _answer_text(step: Step) -> str:
    delay = step.get('delay')
    extra = t(' after {delay} s', delay=delay) if delay not in {'', '0'} else ''
    return step.get('code') + extra


SUMMARIES: dict[str, Callable[[Step], str]] = {
    'number': lambda s: s.get('value'),
    'dial': lambda s: t(
        'waits {expect} for {timeout} s', expect=s.get('expect'), timeout=s.get('timeout')
    ),
    'answer': _answer_text,
    'wait': lambda s: f'{s.get("seconds")} s',
    'hold': lambda s: f'{s.get("seconds")} s',
    'send_dtmf': lambda s: s.get('digits') or t('any'),
    'expect_dtmf': lambda s: s.get('digits') or t('any'),
    'amd': lambda s: t('waits {expect}', expect=s.get('expect')),
    'quality': lambda s: t(
        'MOS ≥ {min_mos} · loss ≤ {max_loss}%',
        min_mos=s.get('min_mos'),
        max_loss=s.get('max_loss'),
    ),
    'play': lambda s: s.get('wav').replace('\\', '/').rsplit('/', 1)[-1] or '—',
    'hangup': lambda s: s.get('expect_code'),
    'menu': lambda s: s.get('options'),
    'say': lambda s: f'"{s.get("text")[:40]}"',
    'listen': lambda s: (
        t('contains "{want}"', want=s.get('contains'))
        if s.get('contains')
        else t('up to {timeout} s', timeout=s.get('timeout'))
    ),
    'goto': lambda s: f'→ {s.get("target")}',
    'transfer': lambda s: f'→ {s.get("target")}',
    'for_each': lambda s: t(
        '${{{var}}} in {value}', var=s.get('var'), value=s.get('value')
    )
    + _pace(s),
    'if': lambda s: (
        f'{s.get("left")} {dict(IF_OPS).get(s.get("op"), s.get("op"))} {s.get("right")}'
    ),
    'repeat': lambda s: f'{s.get("times")}\N{MULTIPLICATION SIGN}' + _pace(s),
    'set_var': lambda s: f'${{{s.get("name")}}} = {s.get("value")}',
    'notify': lambda s: s.get('title'),
    'webhook': lambda s: s.get('url'),
    'sip_request': lambda s: t(
        '{method} · waits {expect}', method=s.get('method'), expect=s.get('expect')
    ),
    'expect_audio': lambda s: t(
        '{min_ms} ms in {timeout} s', min_ms=s.get('min_ms'), timeout=s.get('timeout')
    ),
    'trigger': _trigger_text,
}  # fmt: skip


def summary(step: Step) -> str:
    """The card line: what the step will do, with its values."""
    make = SUMMARIES.get(step.kind)
    return make(step) if make else ''
