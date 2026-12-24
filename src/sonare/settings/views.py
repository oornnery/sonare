"""The Settings page: section navigation on the left, the section on the right."""

from __future__ import annotations

from ardor import (
    Alert,
    Appearance,
    Button,
    Card,
    Column,
    DescriptionList,
    Element,
    Grid,
    Icon,
    Input,
    PageHeader,
    Row,
    Select,
    Separator,
    Slider,
    SortableList,
    Switch,
    Text,
    TextArea,
    ToggleGroup,
)

from sonare import autostart, i18n
from sonare.desk.panes import page_top
from sonare.desk.state import DeskState, tray_running
from sonare.i18n import t
from sonare.settings.config_view import config, config_actions
from sonare.settings.integrations import hook_dialog, webhooks
from sonare.settings.prefs import RECORD_FIELDS, record_name
from sonare.settings.state import SettingsState
from sonare.settings.updates_view import check_updates_row
from sonare.settings.variables_view import env_dialog, variable_dialog, variables
from sonare.settings.voice import voice
from sonare.state import SYSTEM_DEVICE, Sonare
from sonare.telephony.captures import MAX_CALLS
from sonare.telephony.models import TRANSPORTS

DEFAULT_CODECS = ('PCMA', 'PCMU')  # what simple-phone offers without a list (auto)
# the texts of the Ardor Appearance panel (in English, unless said otherwise)
LOOK_LABELS = {
    'title': t('Appearance'),
    'description': t('Applies instantly.'),
    'mode': t('Mode'),
    'base': t('Base color'),
    'accent': t('Accent'),
    'radius': t('Radius'),
    'scale': t('Scale'),
    'motion': t('Animations'),
    'motion_description': t('Off, takes effect instantly.'),
    'default': t('Default'),
    'light': t('Light'),
    'dark': t('Dark'),
    'system': t('System'),
    'blue': t('Blue'),
    'violet': t('Violet'),
    'pink': t('Pink'),
    'red': t('Red'),
    'orange': t('Orange'),
    'yellow': t('Yellow'),
    'green': t('Green'),
}
SECTIONS = {
    'variables': (
        t('Variables'),
        'variable',
        t('Use ${name} in numbers, headers, webhooks and scripts; each environment has its own.'),
    ),
    'audio': (
        t('Audio'),
        'headphones',
        t('Devices and volume apply right away; media, echo and codecs from the next connection.'),
    ),
    'network': (t('Network and NAT'), 'globe', t('Applies to all accounts. Saving reconnects.')),
    'recording': (
        t('Recording'),
        'circle-dot',
        t('Both sides go to a WAV, one per channel. Each file stays with its call, in History.'),
    ),
    'voice': (
        t('Voice'),
        'mic',
        t(
            'Speak and Listen in scripts: the voice and the model you choose. '
            'Nothing is downloaded on its own.'
        ),
    ),
    'webhooks': (
        t('Webhooks'),
        'webhook',
        t('POST with JSON for each checked event. Failures appear in Logs.'),
    ),
    'general': (
        t('General'),
        'sliders-horizontal',
        t('Server monitor, quality alert and the SIP engine.'),
    ),
    'appearance': (
        t('Appearance'),
        'palette',
        t('Theme, colors, radius and scale of this window. They apply right away and are saved.'),
    ),
    'config': (
        'config.toml',
        'file-cog',
        t('Accounts, variables, webhooks and preferences as text, without passwords.'),
    ),
}
FORM_SECTIONS = ('audio', 'network', 'recording', 'voice', 'general')


def page(s: Sonare):
    p = s.prefs
    with Column(gap=4):
        yield from page_top(
            t('Settings'),
            description=t(
                'Audio, network, variables and the rest of the app. Saved on this computer.'
            ),
        )
        with Element('div', classes='st-layout'):
            with Element('nav', classes='st-nav'):
                yield from nav(p)
            with Column(gap=4, key='settings-section', css={'min-width': '0'}):
                title, _, description = SECTIONS[p.section]
                yield PageHeader(title, *section_actions(p), description=description)
                yield Separator()
                yield from SECTION_VIEWS[p.section](s)
                if p.section in FORM_SECTIONS:
                    with Element('div', classes='st-bar'):
                        yield from save_bar(p)
    yield variable_dialog(p)
    yield env_dialog(p)
    yield hook_dialog(p)


def nav(p: SettingsState):
    for key, (title, icon, _) in SECTIONS.items():
        yield Button(
            title,
            icon=icon,
            variant='secondary' if p.section == key else 'ghost',
            on_click=SettingsState.go,
            value=key,
            key=f'section-{key}',
            justify='start',
            width='100%',
        )
    with Element('div', classes='st-nav-foot'):
        yield Separator()
        for label, icon, handler, tip, key in transfer_actions():
            yield Button(
                label,
                icon=icon,
                variant='ghost',
                size='sm',
                justify='start',
                width='100%',
                on_click=handler,
                tooltip=tip,
                key=key,
            )


def transfer_actions():
    yield (
        t('Export...'), 'download', Sonare.export_config,
        t('Saves the settings to a .zip; the passwords only with a passphrase'), 'export-config',
    )  # fmt: skip
    yield (
        t('Import...'), 'upload', Sonare.import_config,
        t('Brings the settings from an exported .zip'), 'import-config',
    )  # fmt: skip


def section_actions(p: SettingsState):
    if p.section == 'variables':
        yield Button(
            t('New variable'),
            icon='plus',
            variant='primary',
            size='sm',
            on_click=SettingsState.new_variable,
            key='new-variable',
        )
    elif p.section == 'webhooks':
        yield Button(
            t('New webhook'),
            icon='plus',
            variant='primary',
            size='sm',
            on_click=SettingsState.new_hook,
            key='new-hook',
        )
    elif p.section == 'config':
        yield from config_actions(p)


def save_bar(p: SettingsState):
    changed = p.dirty()
    if p.error:
        yield Alert(t('Not saved'), p.error, tone='destructive')
    with Card(pad=3, key='prefs-bar'), Row(gap=2, align='center'):
        yield Button(
            t('Save'),
            icon='save',
            variant='primary',
            size='sm',
            on_click=SettingsState.save,
            disabled=not changed,
            key='prefs-save',
        )
        yield Button(
            t('Discard'),
            icon='undo-2',
            variant='ghost',
            size='sm',
            on_click=SettingsState.discard,
            disabled=not changed,
            key='prefs-discard',
        )
        yield Icon('info' if changed else 'check', size=16)
        yield Text(
            t('You have unsaved changes') if changed else t('All saved'),
            size='sm',
            muted=True,
            truncate=True,
        )


# ---------------------------------------------------------------- audio


def audio(s: Sonare):
    yield from devices(s)
    yield from media(s.prefs)
    yield from codecs(s)
    yield from keyboard_and_incoming()


def devices(s: Sonare):
    system = [(str(SYSTEM_DEVICE), t('System default'))]
    inputs = system + [(str(d.id), d.name) for d in s.devices if d.inputs]
    outputs = system + [(str(d.id), d.name) for d in s.devices if d.outputs]
    running = s.engine == 'running'
    with Card(
        title=t('Devices'),
        description=t('They apply right away, also on the following calls.'),
    ):
        with Grid(cols=2, gap=3):
            yield Select(
                str(s.capture),
                inputs,
                label=t('Microphone'),
                key='capture',
                on_change=Sonare.choose_capture,
            )
            yield Select(
                str(s.playback),
                outputs,
                label=t('Speaker'),
                key='playback',
                on_change=Sonare.choose_playback,
            )
        yield from gains(s)
        with Row(gap=2):
            yield Button(
                t('Play a test tone'),
                icon='volume-2',
                variant='outline',
                size='sm',
                on_click=Sonare.test_speaker,
                disabled=not running,
            )
            yield Button(
                t('Refresh devices'),
                icon='refresh-cw',
                variant='ghost',
                size='sm',
                on_click=Sonare.refresh_devices,
                disabled=not running,
            )


def gains(s: Sonare):
    yield Slider(
        s.mic_gain,
        max=200,
        step=5,
        label=t('Microphone gain (%)'),
        on_change=Sonare.set_mic_gain,
        key='mic-gain',
    )
    yield Slider(
        s.speaker_gain,
        max=200,
        step=5,
        label=t('Call volume (%)'),
        on_change=Sonare.set_speaker_gain,
        key='speaker-gain',
    )


def media(p: SettingsState):
    with Card(
        title=t('Media'),
        description=t('They apply from the next connection: saving reconnects.'),
    ):
        yield ToggleGroup(
            SettingsState.media,
            [('mic', 'mic'), ('silent', 'silent'), ('echo', 'echo')],
            required=True,
            label=t('Call media'),
            key='media',
        )
        yield Text(t('silent and echo are for testing.'), size='xs', muted=True)
        yield Slider(
            p.ec_tail,
            max=500,
            step=25,
            label=t('Echo cancellation: {value} ms', value=p.ec_tail),
            on_change=SettingsState.set_ec_tail,
            key='ec-tail',
        )
        yield Text(t('200 ms works for most. 0 turns it off.'), size='xs', muted=True)
    with Card(
        title=t('Simulate packet loss'),
        description=t('Throws away part of the audio of every call, to hear a bad network.'),
    ):
        yield Slider(
            p.rx_drop_pct,
            max=100,
            label=t('Received audio lost: {value}%', value=p.rx_drop_pct),
            on_change=SettingsState.set_rx_drop,
            key='rx-drop',
        )
        yield Slider(
            p.tx_drop_pct,
            max=100,
            label=t('Sent audio lost: {value}%', value=p.tx_drop_pct),
            on_change=SettingsState.set_tx_drop,
            key='tx-drop',
        )
        yield Text(t('Saving reconnects the accounts. 0 turns it off.'), size='xs', muted=True)


def codecs(s: Sonare):
    with Card(
        title=t('Codecs'),
        description=t(
            'Drag to change the order; the first one is preferred. Applies to all accounts.'
        ),
    ):
        yield from codec_picker(s)


def codec_picker(s: Sonare):
    """The codec list, the same in Settings and the account editor: applies immediately and to
    all."""
    p = s.prefs
    chosen = p.codecs or DEFAULT_CODECS
    names = sorted({c.split('/')[0] for c in s.codecs} | set(chosen))
    yield SortableList(
        chosen, [(n, n) for n in names], on_change=SettingsState.set_codecs, key='codecs'
    )
    if not p.codecs:
        yield Text(
            t('None chosen: PCMA and PCMU apply, the simple-phone default.'),
            size='xs',
            muted=True,
        )
    if not names:
        yield Text(t('The list appears when the SIP engine is running.'), size='xs', muted=True)


def keyboard_and_incoming():
    with Card(title=t('Keypad and incoming calls')):
        yield Switch(
            SettingsState.key_tones,
            t('Key tones'),
            description=t("Plays each dialer key's DTMF tone on the speaker."),
            key='key-tones',
        )
        yield Switch(
            SettingsState.early_media,
            t('Early media (183)'),
            description=t('The caller hears your audio before you answer.'),
            key='early-media',
        )


# ---------------------------------------------------------------- network


def network(s: Sonare):
    p = s.prefs
    with Card(title=t('Ports')):
        with Grid(cols=2, gap=3):
            yield Input(
                p.sip_port,
                label=t('Local SIP port'),
                type='number',
                description=t('Other accounts use the next free ones.'),
                key='sip-port',
            )
            yield Input(
                p.rtp_port,
                label=t('Initial RTP port'),
                type='number',
                description=t('200 ports per account.'),
                key='rtp-port',
            )
        yield Input(
            p.bind_address,
            label=t('Interface (bind)'),
            placeholder=t('all'),
            description=t('Empty: all. With an IP, SIP only listens on it.'),
            key='bind-address',
        )
        yield ToggleGroup(
            SettingsState.transport,
            [(x, x.upper()) for x in TRANSPORTS if x in s.transports or x == p.transport],
            required=True,
            label=t('Transport'),
            key='transport',
        )
        yield Text(t('Applies to all accounts. TLS usually uses port 5061.'), size='xs', muted=True)
    yield from nat(s)


def nat(s: Sonare):
    p = s.prefs
    with Card(title=t('Identification')):
        yield Input(
            p.user_agent,
            label='User-Agent',
            placeholder='Sonare',
            description=t('Empty: Sonare. Saving reconnects.'),
            key='user-agent',
        )
    with Card(title='NAT'):
        yield TextArea(
            p.stun,
            label=t('STUN servers'),
            placeholder='stun.exemplo.com:3478',
            rows=3,
            description=t('One per line, host:port.'),
            key='stun',
        )
        yield Input(
            p.public_address,
            label=t('Public address'),
            placeholder=t('automatic', ctx='masc'),
            description=t('Empty: automatic.'),
            key='public-address',
        )
        with Row(gap=2, align='center'):
            with Column(gap=0, grow=True):
                yield Text(t('NAT type'), weight='medium', size='sm')
                yield Text(
                    p.nat or t('Test with the first saved STUN server.'),
                    size='xs',
                    muted=True,
                    key='nat',
                )
            yield Button(
                t('Detect NAT'),
                icon='radar',
                variant='outline',
                size='sm',
                on_click=SettingsState.detect_nat,
                disabled=s.engine != 'running' or not p.saved.stun,
                key='detect-nat',
            )


# ---------------------------------------------------------------- recording


def recording(s: Sonare):
    p = s.prefs
    with Card(title=t('When to record')):
        yield Switch(
            s.auto_record,
            t('Record automatically'),
            key='auto-record',
            on_change=Sonare.set_auto_record,
            description=t(
                'Starts recording when the call is answered. The Record toggle '
                'on the phone does the same.'
            ),
        )
        yield ToggleGroup(
            SettingsState.record_scope,
            [('all', t('All')), ('in', t('Incoming only')), ('out', t('Outgoing only'))],
            required=True,
            label=t('Which calls'),
            key='record-scope',
        )
    yield from record_files(p)
    yield from retention(p)
    with Card(title=t('Packet capture')):
        yield Switch(
            SettingsState.capture_rtp,
            t('Keep the audio packets of each call'),
            description=t(
                'Adds "Export as PCAP (with audio)" to the last {n} ended calls, for Wireshark. '
                'The packets stay in memory until Sonare quits. Saving reconnects the accounts.',
                n=MAX_CALLS,
            ),
            key='capture-rtp',
        )
    with Card(title=t('Report and .zip of a call')):
        yield Switch(
            SettingsState.hide_digits,
            t('Hide the digits typed in the call'),
            description=t(
                'Each DTMF digit becomes "x", so a PIN does not leave with the file. '
                'Its time, method and duration stay.'
            ),
            key='hide-digits',
        )


def record_files(p: SettingsState):
    with Card(title=t('Files')):
        yield Text(t('Folder'), weight='medium', size='sm')
        with Row(gap=2, align='center'):
            folder = p.record_folder or p.default_folder_path
            yield Text(folder, mono=True, size='sm', truncate=True, grow=True, key='record-folder')
            yield Button(
                t('Choose...'),
                icon='folder-open',
                variant='outline',
                size='sm',
                on_click=SettingsState.choose_folder,
                key='choose-folder',
            )
            yield Button(
                t('Open folder'),
                icon='external-link',
                variant='outline',
                size='sm',
                on_click=SettingsState.open_folder,
                key='open-folder',
            )
            if p.record_folder:
                yield Button(
                    t('Use the default'),
                    variant='ghost',
                    size='sm',
                    on_click=SettingsState.default_folder,
                    key='default-folder',
                )
        fields = ', '.join(f'{{{f}}}' for f in RECORD_FIELDS)
        yield Input(
            p.record_name,
            label=t('File name'),
            placeholder='{date}-{time}_{number}',
            key='record-name',
            description=t(
                'Fields: {fields}. The .wav extension is added automatically.', fields=fields
            ),
        )
        example = record_name(
            p.record_name.value or '{date}',
            number='1002',
            account='Lab_SP',
            direction='out',
            callid='a1b2c3',
        )
        yield Text(t('Example: {example}.wav', example=example), size='xs', muted=True, mono=True)


def retention(p: SettingsState):
    with Card(title=t('Retention')):
        yield Input(
            p.record_keep_days,
            label=t('Keep for (days)'),
            type='number',
            key='keep-days',
            description=t('Older recordings are deleted when the app opens. 0 keeps them forever.'),
        )
        yield Button(
            t('Delete old ones'),
            icon='trash-2',
            variant='outline',
            size='sm',
            on_click=SettingsState.prune_now,
            disabled=p.saved.record_keep_days <= 0,
            key='prune',
        )


# ---------------------------------------------------------------- webhooks


def window_card(d: DeskState):
    """The window options: apply immediately, without going through Save."""
    with Card(title=t('Window'), icon='app-window'):
        yield Switch(
            d.autostart,
            t('Start with the system'),
            on_change=DeskState.set_autostart,
            disabled=not autostart.supported(),
            description=t('Opens Sonare when you log in.')
            if autostart.supported()
            else t('Does not work on this system yet.'),
            key='opt-autostart',
        )
        yield Switch(
            d.start_minimized,
            t('Start minimized'),
            on_change=DeskState.set_start_minimized,
            description=t('Opens the window minimized.'),
            key='opt-minimized',
        )
        tray = tray_running()
        yield Switch(
            d.close_to_tray and tray,
            t('Close to tray'),
            on_change=DeskState.set_close_to_tray,
            disabled=not tray,
            description=t('Closing the window only hides it; Sonare keeps running in the tray.')
            if tray
            else t('Needs the system tray, which is not running.'),
            key='opt-tray',
        )
        yield Switch(
            d.check_updates,
            t('Check for a new version'),
            on_change=DeskState.set_check_updates,
            description=t(
                'Asks GitHub for the latest version when Sonare opens, and shows it on Home. '
                'Off, nothing is asked until you press Check now.'
            ),
            key='opt-updates',
        )
        yield from check_updates_row(d)
        yield Switch(
            d.on_top,
            t('Always on top'),
            on_change=DeskState.set_on_top,
            description=t('Keeps the window above the others.'),
            key='opt-on-top',
        )
        yield Switch(
            d.global_keys,
            t('Global shortcuts'),
            on_change=DeskState.set_global_keys,
            description=t(
                'Ctrl+Alt+A answers, Ctrl+Alt+H hangs up and Ctrl+Alt+S shows the window, '
                'from any app. Not available on Wayland.'
            ),
            key='opt-global-keys',
        )


def general(s: Sonare):
    p = s.prefs
    with Card():
        yield Select(
            i18n.current,
            [(c, i18n.NAMES.get(c, c)) for c in i18n.available()],
            label=t('Language'),
            key='language',
            on_change=SettingsState.choose_language,
        )
        yield Text(t('The language changes the next time Sonare opens.'), size='xs', muted=True)
    yield from window_card(s.desk)
    with Card(title=t('Calls')), Grid(cols=2, gap=3):
        yield Input(
            p.monitor_interval_text,
            label=t('OPTIONS monitor every (s)'),
            type='number',
            description=t('From 5 to 3600 s. Applies to accounts with Monitor on.'),
            key='monitor-interval',
        )
        yield Input(
            p.mos_alert,
            label=t('Alert when MOS is below'),
            description=t('Sends a call.low_mos webhook. 0 turns it off.'),
            key='mos-alert',
        )
    with Card(title=t('Messages')):
        yield Switch(
            SettingsState.send_typing,
            t('Send the typing notice'),
            description=t('The other side sees that you are writing a message.'),
            key='send-typing',
        )
    with Card(title=t('SIP engine'), icon='cpu'):
        from sonare.ui.manage import ENGINE

        yield DescriptionList(
            {
                t('State'): ENGINE[s.engine][0],
                t('Version'): s.engine_detail or '—',
                t('Codecs'): ', '.join(c.split('/')[0] for c in s.codecs) or '—',
            }
        )
        yield Button(
            t('Network changed'),
            icon='refresh-cw',
            variant='outline',
            size='sm',
            tooltip=t('Redoes transports and registrations after a network change'),
            on_click=Sonare.network_changed,
            disabled=s.engine != 'running',
        )


def appearance(s: Sonare):
    with Card(
        title=t('Theme'),
        description=t(
            'Light, dark or system mode, base color, accent color, radius, scale and animations.'
        ),
    ):
        yield Appearance(
            SettingsState.look,
            heading=False,
            labels=LOOK_LABELS,
            on_change=SettingsState.restyle,
            key='appearance',
        )


SECTION_VIEWS = {
    'variables': variables,
    'audio': audio,
    'network': network,
    'recording': recording,
    'voice': voice,
    'webhooks': webhooks,
    'general': general,
    'appearance': appearance,
    'config': config,
}
