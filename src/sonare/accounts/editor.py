"""The editor of one account, as a page: a card with the essentials, everything else inside
Advanced (closed at first), and the save bar at the end."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ardor import (
    Alert,
    Badge,
    Button,
    Card,
    Collapsible,
    Column,
    Element,
    Grid,
    Icon,
    Input,
    Row,
    Select,
    SortableList,
    Spacer,
    Switch,
    Text,
    TextArea,
    ToggleGroup,
)

from sonare.accounts.form import RULE_LABELS, AccountForm, changed_options, dirty, preview
from sonare.desk.panes import page_top
from sonare.i18n import t
from sonare.settings.variables import expand
from sonare.settings.views import codec_picker
from sonare.state import Sonare

if TYPE_CHECKING:
    from sonare.accounts.form import RuleForm

KINDS = [('register', t('Register')), ('ip', t('By IP')), ('local', t('Local'))]
KIND_INFO = {
    'register': t('REGISTER with user and password: the PBX extension.'),
    'ip': t('The server trusts your IP, with no REGISTER or password: trunks.'),
    'local': t('No server: calls sip:user@ip directly. Good for tests.'),
}
PRACK = [('off', t('Off')), ('optional', t('Optional')), ('mandatory', t('Mandatory'))]
TIMER = [
    ('off', t('Off')),
    ('optional', t('Optional')),
    ('required', t('Required')),
    ('always', t('Always')),
]
DTMF = [
    ('rfc4733', 'RFC 4733'),
    ('info', t('SIP INFO')),
    ('inband', t('In-band (in the audio)')),
]
RINGTONES = [('default', t('Default')), ('none', t('Silent'))]
SRTP = [('disabled', t('Off')), ('optional', t('Optional')), ('mandatory', t('Mandatory'))]
FEATURES = (
    (
        'accept_transfers',
        t('Accept transfer (REFER)'),
        t('The other side can transfer this call.'),
    ),
    (
        'follow_redirects',
        t('Follow 3xx redirect'),
        t('Calls the destination of a 302 on its own.'),
    ),
    (
        'amd',
        t('Detect who answered (AMD)'),
        t('Made calls: human, machine or voicemail, shown in Logs.'),
    ),
    (
        'rtt',
        t('Real-time text (RTT)'),
        t('Offers a text stream; what arrives is shown in Logs when the call ends.'),
    ),
    ('mwi', t('Voicemail (MWI)'), t('Voicemail notice.')),
    (
        'busy_if_in_call',
        t('Busy if on a call'),
        t('Rejects with 486 when there is already a call on this account.'),
    ),
    (
        'dnd',
        t('Do not disturb'),
        t('Rejects all incoming calls on this account with 486.'),
    ),
    (
        'monitor',
        t('Monitor with OPTIONS'),
        t('Shows latency and warns if the server stops.'),
    ),
    (
        'auto_answer',
        t('Answer automatically'),
        t('Every incoming call on this account is answered without asking.'),
    ),
)


def page(s: Sonare):
    f = s.form
    saved = next((v.account for v in s.accounts if v.account.id == f.id), None)
    title = (saved.label if saved else '') or t('New account')
    if saved:
        kind = dict(KINDS)[saved.kind]
        description = f'{kind} · {saved.user}@{saved.server}:{saved.port}'
    else:
        description = t(
            'PBX extension (Register), IP trunk or Local account for tests. It '
            'only joins the list when saved.'
        )
    actions = []
    if saved:
        actions.append(
            Button(
                t('Test'),
                variant='outline',
                size='sm',
                on_click=Sonare.test_account,
                value=saved.id,
                tooltip=t('REGISTER again and an OPTIONS to the server (with what is saved)'),
                disabled=not saved.enabled or s.engine != 'running',
                key='f-test',
            )
        )
    with Column(gap=4, key='account-form'):
        yield from page_top(
            title,
            *actions,
            description=description,
            back=t('Accounts'),
            on_back=Sonare.cancel_form,
        )
        if f.error:
            yield Alert(t('Not saved'), f.error, tone='destructive')
        yield essentials(f, saved is not None and saved.id in s.passwords)
        with Collapsible(
            title=advanced_title(changed_options(f)),
            open=AccountForm.advanced,
            cls='acc-advanced',
            key='f-advanced',
        ):
            yield general(f)
            yield server(f, s.prefs.saved.transport)
            yield media(s)
            yield features(f)
            yield dialing(s)
            yield advanced(f)
        yield save_bar(f, saved)


def advanced_title(changed: int) -> str:
    if not changed:
        return t('Advanced')
    if changed == 1:
        return t('Advanced · 1 option changed')
    return t('Advanced · {n} options changed', n=changed)


def essentials(f: AccountForm, stored: bool):
    """What an account needs to work. The rest is under Advanced, with a default that works."""
    local = f.kind == 'local'
    with Card(key='f-essentials'):
        yield ToggleGroup(
            AccountForm.kind,
            KINDS,
            required=True,
            label=t('Type'),
            key='f-kind',
        )
        yield Text(KIND_INFO[f.kind], size='xs', muted=True)
        yield Input(
            f.label,
            label=t('Name'),
            placeholder=t('Extension 1001'),
            description=t('How the account appears in the app.'),
            key='f-label',
        )
        with Row(gap=3):
            yield Input(
                f.server,
                label=t('Server'),
                placeholder=t('127.0.0.1 (optional)') if local else 'pbx.exemplo.com.br',
                key='f-server',
                grow=True,
            )
            yield Input(f.port, label=t('Port'), type='number', key='f-port', width='140px')
        with Grid(cols=2, gap=3):
            yield Input(
                f.user,
                label=t('User (extension)'),
                placeholder='1001',
                description=t('Goes in From and Contact.'),
                key='f-user',
            )
            if f.kind == 'register':
                yield from password(f, stored)


def general(f: AccountForm):
    with Card(title=t('General')):
        with Grid(cols=2, gap=3):
            yield Input(
                f.display_name,
                label=t('Display name'),
                description=t('The name the other side sees.'),
                key='f-display',
            )
            yield Input(
                f.description,
                label=t('Description'),
                description=t('Free text, just for you. Shows in the account list.'),
                key='f-description',
            )
        yield Switch(
            AccountForm.enabled,
            t('Active'),
            description=t('Off: the account is saved but does not register or receive calls.'),
            key='f-enabled',
        )


def server(f: AccountForm, transport: str):
    with Card(title=t('Server and authentication')):
        with Grid(cols=2, gap=3):
            yield Input(
                f.domain,
                label=t('Domain'),
                description=t('Empty: uses the server.'),
                key='f-domain',
            )
            yield Input(
                f.proxy,
                label=t('Outbound proxy'),
                placeholder=t('none'),
                description=t('Leave empty if you are not sure.'),
                key='f-proxy',
            )
            if f.kind == 'register':
                yield Input(
                    f.auth_user,
                    label=t('Authentication user'),
                    description=t(
                        'Only when it differs from the extension (auth_user). '
                        'Common in Asterisk with its own user.'
                    ),
                    key='f-auth',
                )
        if f.kind == 'register':
            yield Switch(
                AccountForm.remember,
                t('Store the password in the system vault'),
                key='f-remember',
                description=t('Off: the password is valid only until Sonare closes.'),
            )
        yield Text(
            t(
                (
                    'Transport: {transport}. Applies to all accounts: change it in '
                    'Settings > Network and NAT.'
                ),
                transport=transport.upper(),
            ),
            size='xs',
            muted=True,
        )


def password(f: AccountForm, stored: bool):
    if f.clear_password:
        placeholder = t('will be removed on save')
    else:
        placeholder = t('stored in the system vault') if stored else None
    with Row(gap=2, align='end'):
        yield Input(
            f.password,
            label=t('Password'),
            type='password',
            key='f-password',
            autocomplete='off',
            placeholder=placeholder,
            disabled=f.clear_password,
            grow=True,
            description=t(
                'On save, it goes to the system vault. Never stored in the database or in exports.'
            ),
        )
        if stored:
            yield Button(
                t('Keep') if f.clear_password else t('Remove'),
                variant='ghost',
                size='sm',
                tooltip=t('Deletes the stored password on save'),
                on_click=Sonare.toggle_clear_password,
                key='f-clear-password',
            )


def media(s: Sonare):
    with Card(title=t('Media and signaling')):
        yield Text(t('Codecs'), weight='medium', size='sm')
        yield Text(t('Drag to change the order. Applies to all accounts.'), size='xs', muted=True)
        yield from codec_picker(s)
        with Grid(cols=2, gap=3):
            yield Select(
                AccountForm.dtmf,
                DTMF,
                label='DTMF',
                description=t('RFC 4733 is the most widely accepted.'),
            )
            yield Select(
                AccountForm.prack,
                PRACK,
                label='100rel (PRACK)',
                description=t('Some trunks require it.'),
            )
            yield Select(
                AccountForm.session_timer,
                TIMER,
                label='Session timer',
                description=t('Detects a dropped call.'),
            )
            yield Select(
                AccountForm.srtp,
                SRTP,
                label='SRTP',
                description=t('Encrypts the audio. Needs TLS transport; both sides must accept.'),
            )
        yield Switch(
            AccountForm.ice,
            'ICE / STUN',
            description=t('Turn off on a local network. STUN lives in Settings > Network and NAT.'),
        )


def features(f: AccountForm):
    with Card(title=t('Features')):
        for name, label, description in FEATURES:
            yield Switch(
                getattr(AccountForm, name), label, description=description, key=f'f-{name}'
            )
        yield from incoming(f)


def incoming(f: AccountForm):
    """The ring and the wait before auto-answering."""
    custom = f.ringtone not in ('', 'none')
    options = [*RINGTONES, ('file', Path(f.ringtone).name if custom else t('WAV file...'))]
    with Grid(cols=2, gap=3):
        yield Select(
            'file' if custom else f.ringtone or 'default',
            options,
            label=t('Ringtone'),
            on_change=Sonare.choose_ringtone,
            description=f.ringtone
            if custom
            else t("For incoming calls: the app's, none or your own WAV."),
            key='f-ringtone',
        )
        yield Input(
            f.auto_answer_delay,
            label=t('Answer after (s)'),
            type='number',
            disabled=not f.auto_answer,
            description=t('Rings this long before answering on its own. 0 answers at once.'),
            key='f-auto-delay',
        )


def dialing(s: Sonare):
    f = s.form
    with Card(
        title=t('Dialing'),
        description=t(
            'Applied to every number dialed through this account: dial plan, '
            'rules, prefix and suffix, in that order.'
        ),
    ):
        yield affixes(f)
        yield Input(
            f.dialplan,
            label=t('Dial plan'),
            placeholder='<0:+55>xx.|<:+5511>xxxxxxxx',
            key='f-dialplan',
            description=t(
                'Patterns separated by |, as in MicroSIP. x is one digit, [2-9] '
                'one digit from the range, . repeats the previous one and '
                '<0:+55> replaces 0 with +55. The first pattern that matches '
                'the whole number applies; with none, the number goes as typed. '
                'Runs before the rules.'
            ),
        )
        yield from rules(f)
        yield Input(
            f.probe,
            label=t('Test'),
            placeholder=t('number to test'),
            key='f-probe',
            debounce=250,
            description=t(
                'Shows the number as it will go out with what is in the form (before saving).'
            ),
        )
        result = preview(f, lambda text: expand(text, s.prefs.preview_values()))
        if result:
            tone = result.startswith('→')
            yield Text(result, mono=tone, size='sm', muted=not tone, key='f-preview')


def affixes(f: AccountForm):
    with Grid(cols=2, gap=3):
        yield Input(
            f.prefix,
            label=t('Prefix'),
            placeholder=t('none'),
            description=t(
                'Goes in front of every number, after the rules. E.g.: 0 to get an outside line.'
            ),
            key='f-prefix',
        )
        yield Input(
            f.suffix,
            label=t('Suffix'),
            placeholder=t('none'),
            description=t('Goes at the end of every number, after the rules.'),
            key='f-suffix',
        )


def rules(f: AccountForm):
    yield Text(t('Dialing rules'), weight='medium', size='sm')
    yield Text(
        t(
            'They run in order; stop ends the list. Drag to reorder; removing '
            'it from the list turns the rule off.'
        ),
        size='xs',
        muted=True,
    )
    if not f.rules:
        yield Text(
            t('No rule: the number goes as typed.'),
            size='xs',
            muted=True,
        )
    else:
        options = [(str(i), f'{i + 1}. {_summary(r)}') for i, r in enumerate(f.rules)]
        chosen = [str(i) for i, r in enumerate(f.rules) if r.enabled]
        yield SortableList(chosen, options, on_change=Sonare.order_rules, key='f-rules-order')
        for index, rule in enumerate(f.rules):
            yield rule_row(index, rule)
    yield Button(
        t('Add rule'),
        icon='plus',
        variant='outline',
        size='sm',
        on_click=Sonare.add_rule,
        key='f-add-rule',
    )


def _summary(rule: RuleForm) -> str:
    value = rule.value.value
    return f'{RULE_LABELS[rule.action]} {value}'.strip()


def rule_row(index: int, rule: RuleForm):
    with Card(pad=3, key=f'rule-{index}'), Row(gap=2, align='end'):
        yield Badge(str(index + 1), tone='outline')
        yield Select(
            rule.action,
            list(RULE_LABELS.items()),
            label=t('Action'),
            on_change=Sonare.set_rule_action,
            value=index,
            key=f'rule-action-{index}',
            width='160px',
        )
        if rule.action != 'stop':
            yield Input(
                rule.value,
                label=t('Value'),
                placeholder=t('value or pattern'),
                key=f'rule-value-{index}',
                grow=True,
            )
        if rule.action in ('replace', 'regex'):
            yield Input(
                rule.replacement,
                label=t('Replacement'),
                placeholder=t('replacement ($1)'),
                key=f'rule-replacement-{index}',
                grow=True,
            )
        yield Input(
            rule.starts_with,
            label=t('Starts with'),
            placeholder='0, 00',
            key=f'rule-starts-{index}',
        )
        yield from rule_buttons(index)


def rule_buttons(index: int):
    yield Button(
        icon='copy',
        variant='ghost',
        size='sm',
        tooltip=t('Duplicate'),
        on_click=Sonare.duplicate_rule,
        value=index,
        key=f'rule-copy-{index}',
    )
    yield Button(
        icon='trash-2',
        variant='ghost',
        size='sm',
        tooltip=t('Remove'),
        on_click=Sonare.remove_rule,
        value=index,
        key=f'rule-remove-{index}',
    )


def advanced(f: AccountForm):
    with Card(title=t('Headers and limits')):
        yield TextArea(
            f.headers,
            label=t('Extra INVITE headers'),
            placeholder='X-Cliente: ${cliente}',
            rows=3,
            key='f-headers',
            description=t(
                'One per line, Name: value. Sent on every call of this account; they accept ${var}.'
            ),
        )
        yield limits(f)
        if f.id:
            yield Input(
                f.id,
                label=t('Account ID'),
                readonly=True,
                description=t('Fixed: links the account to history and contacts.'),
                key='f-id',
            )


def limits(f: AccountForm):
    with Grid(cols=3, gap=3):
        yield Input(
            f.max_calls,
            label=t('Simultaneous calls'),
            type='number',
            description=t('Limit for this account, for dialing and incoming calls.'),
            key='f-max-calls',
        )
        yield Input(
            f.calls_per_second,
            label=t('Calls per second'),
            placeholder=t('no limit'),
            description=t('Empty: no limit.'),
            key='f-cps',
        )
        yield Input(
            f.local_port,
            label=t('Local SIP port'),
            type='number',
            placeholder=t('automatic'),
            description=t('Empty: the next free one after the Settings port.'),
            key='f-local-port',
        )
        yield Input(
            f.keepalive,
            label=t('UDP keep alive (s)'),
            type='number',
            description=t('Packet to keep the NAT open. 0 turns it off.'),
            key='f-keepalive',
        )
        yield Input(
            f.register_expires,
            label=t('Registration expiry (s)'),
            type='number',
            description=t('The Expires requested in REGISTER.'),
            key='f-expires',
        )


def save_bar(f: AccountForm, saved):
    changed = dirty(f, saved)
    with Element('div', classes='save-bar'), Card(pad=3, key='f-bar'), Row(gap=2, align='center'):
        yield Icon('info' if changed else 'check', size=16)
        if saved is None:
            yield Text(t('New account, not saved yet'), size='sm', muted=True)
        else:
            yield Text(
                t('You have unsaved changes') if changed else t('All saved'),
                size='sm',
                muted=True,
            )
        yield Spacer()
        yield Button(
            t('Discard'),
            icon='undo-2',
            variant='ghost',
            size='sm',
            tooltip=t('Reverts to what is saved'),
            on_click=Sonare.discard_form,
            disabled=not changed,
            key='f-discard',
        )
        yield Button(
            t('Create account') if saved is None else t('Save and reconnect'),
            icon='save',
            variant='primary',
            size='sm',
            on_click=Sonare.save_account,
            disabled=not changed,
            key='f-save',
        )
