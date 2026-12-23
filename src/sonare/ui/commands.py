"""The commands the user picks: palette (Ctrl+K), menu bar and the Shortcuts and About dialogs.

Palette and menus point at the same handlers as the keyboard (`ui.keys`) and the dialer buttons.
"""

from __future__ import annotations

import platform
from importlib.metadata import version
from typing import TYPE_CHECKING

from ardor import (
    Button,
    CommandPalette,
    DescriptionList,
    Dialog,
    Menubar,
    MenubarMenu,
    MenuCheck,
    MenuItem,
    MenuLabel,
    MenuRadio,
    MenuSeparator,
    Shortcuts,
    navigate,
)

from sonare import __version__, paths
from sonare.desk.state import DeskState
from sonare.i18n import t
from sonare.paths import data_dir
from sonare.settings.views import SECTIONS
from sonare.state import Sonare
from sonare.telephony.models import DIRECT
from sonare.ui.keys import hint, shortcuts

if TYPE_CHECKING:
    from ardor.components.overlay import MenuEntry

# page → (title, icon); the order is the sidebar's
PAGES = {
    'home': (t('Home'), 'house'),
    'history': (t('History'), 'history'),
    'contacts': (t('Contacts'), 'user'),
    'messages': (t('Messages'), 'message-square'),
    'accounts': (t('Accounts'), 'users'),
    'automation': (t('Scripts'), 'scroll-text'),
    'logs': (t('Logs'), 'file-text'),
    'tools': (t('Tools'), 'wrench'),
}
CRUMB = ' › '  # noqa: RUF001 - the path separator of Settings items
ALL_PAGES = PAGES | {'settings': (t('Settings'), 'sliders-horizontal')}


def check_updates(s: Sonare) -> None:
    """Help > Check for updates: asks once and shows the answer in Settings > General."""
    s.desk.check_now()
    s.prefs.go('general')
    navigate('settings')


def item(name: str, text: str, handler, icon: str, hotkey: str = '', **props) -> MenuItem:
    """A command with a stable name (`item:<name>`) and its key (name from `ui.keys.KEYS`)."""
    shortcut = hint(hotkey) if hotkey else None
    return MenuItem(text, handler, icon=icon, shortcut=shortcut, key=name, **props)


def call_items(s: Sonare) -> list[MenuItem]:
    """The active call's commands; only those that apply now: no call, none."""
    call = s.active_call()
    if call is None:
        return []
    ringing = [item('answer', t('Answer'), Sonare.answer_ringing, 'phone', 'answer')]
    return [
        *(ringing if s.ringing_call() is not None else []),
        item('hangup', t('Hang up'), Sonare.hangup_live, 'phone-off', 'hangup'),
        item(
            'mute',
            t('Unmute') if call.muted else t('Mute'),
            Sonare.mute_active,
            'mic-off',
            'mute',
        ),
        item(
            'hold',
            t('Resume') if call.held else t('Hold'),
            Sonare.hold_active,
            'pause',
            'hold',
        ),
        item('keypad', t('Keypad'), DeskState.open_dialer, 'keyboard'),
        item('transfer', t('Transfer'), Sonare.transfer_active, 'phone-forwarded', 'transfer'),
    ]


def palette(s: Sonare):
    # what is typed without finding a command becomes "Call <text>": same path as the dialer
    return CommandPalette(
        open=Sonare.palette,
        placeholder=t('Search or call...'),
        on_submit=Sonare.dial_typed,
        submit_label=t('Call {query}'),
        key='palette',
        items=[
            MenuLabel(t('Go to')),
            *(
                MenuItem(title, icon=icon, to=page, key=f'go-{page}')
                for page, (title, icon) in ALL_PAGES.items()
            ),
            *(
                item(
                    f'settings-{key}',
                    f'{t("Settings")}{CRUMB}{title}',
                    Sonare.open_settings,
                    icon,
                    value=key,
                )
                for key, (title, icon, _) in SECTIONS.items()
            ),
            MenuLabel(t('Phone')),
            item('phone', t('Open the phone'), DeskState.toggle_dialer, 'phone', 'phone'),
            item('redial', t('Redial'), Sonare.redial, 'rotate-ccw', 'redial'),
            *call_items(s),
            MenuLabel(t('Actions')),
            item('new-account', t('New account'), Sonare.new_account, 'plus'),
            item('new-contact', t('New contact'), Sonare.new_contact, 'user-plus', 'contact'),
            item('new-script', t('New script'), Sonare.new_script, 'scroll-text'),
            item('import-contacts', t('Import contacts'), Sonare.import_contacts, 'upload'),
            item('import-accounts', t('Import accounts'), Sonare.import_accounts, 'upload'),
            item('export-accounts', t('Export accounts'), Sonare.export_accounts, 'download'),
            item('reconnect', t('Reconnect accounts'), Sonare.reconnect, 'refresh-cw'),
            item('shortcuts', t('Shortcuts'), DeskState.show_shortcuts, 'keyboard', 'shortcuts'),
            item('about', t('About Sonare'), DeskState.show_about, 'info'),
            item('quit', t('Quit'), Sonare.quit, 'log-out', 'quit'),
        ],
    )


def open_palette(s: Sonare) -> None:
    s.palette = True


def customize_home(s: Sonare) -> None:
    s.desk.edit_home()
    navigate('home')


def profile_items() -> list[MenuEntry]:
    return [
        MenuRadio(
            paths.active_profile(),
            [(p, t('Default') if p == paths.DEFAULT_PROFILE else p) for p in paths.profiles()],
            Sonare.switch_profile,
        ),
        item('brand-profile', t('New profile'), Sonare.ask_profile, 'plus'),
    ]


def brand_menu(s: Sonare) -> list[MenuEntry]:
    """The menu under the app name in the sidebar: the everyday commands in one place."""
    return [
        MenuLabel(t('File')),
        item('brand-account', t('New account'), Sonare.new_account, 'user-plus'),
        item('brand-contact', t('New contact'), Sonare.new_contact, 'user', 'contact'),
        item('brand-script', t('New script'), Sonare.new_script, 'plus'),
        item('brand-import', t('Import contacts'), Sonare.import_contacts, 'upload'),
        MenuSeparator(),
        item(
            'brand-config', t('Edit config.toml'), Sonare.open_settings, 'file-cog', value='config'
        ),
        item('brand-data', t('Open data folder'), DeskState.open_data, 'folder'),
        item('brand-reconnect', t('Reconnect accounts'), Sonare.reconnect, 'refresh-cw'),
        MenuLabel(t('Profile')),
        *profile_items(),
        MenuLabel(t('View')),
        item('brand-customize', t('Customize Home'), customize_home, 'layout-grid'),
        MenuCheck(t('Always on top'), s.desk.on_top, DeskState.set_on_top, icon='pin'),
        item('brand-full', t('Full screen'), DeskState.toggle_fullscreen, 'maximize', 'fullscreen'),
        MenuLabel(t('Help')),
        item('brand-search', t('Search or run a command'), open_palette, 'search', 'palette'),
        item('brand-keys', t('Shortcuts'), DeskState.show_shortcuts, 'keyboard', 'shortcuts'),
        item('brand-updates', t('Check for updates'), check_updates, 'refresh-cw'),
        item('brand-about', t('About Sonare'), DeskState.show_about, 'info'),
        MenuSeparator(),
        item('brand-quit', t('Quit'), Sonare.quit, 'log-out', 'quit', destructive=True),
    ]


def file_menu() -> list[MenuEntry]:
    return [
        item('new-account', t('New account'), Sonare.new_account, 'plus'),
        item('new-contact', t('New contact'), Sonare.new_contact, 'user-plus', 'contact'),
        item('new-script', t('New script'), Sonare.new_script, 'scroll-text'),
        MenuSeparator(),
        item('import-contacts', t('Import contacts'), Sonare.import_contacts, 'upload'),
        item('import-accounts', t('Import accounts'), Sonare.import_accounts, 'upload'),
        item('export-accounts', t('Export accounts'), Sonare.export_accounts, 'download'),
        MenuSeparator(),
        item('import-config', t('Import everything...'), Sonare.import_config, 'upload'),
        item('export-config', t('Export everything...'), Sonare.export_config, 'download'),
        MenuSeparator(),
        item('reconnect', t('Reconnect accounts'), Sonare.reconnect, 'refresh-cw'),
        MenuItem(t('Settings'), to='settings', icon='sliders-horizontal', key='go-settings'),
        MenuSeparator(),
        item('quit', t('Quit'), Sonare.quit, 'log-out', 'quit', destructive=True),
    ]


def view_menu(s: Sonare) -> list[MenuEntry]:
    return [
        *(
            MenuItem(title, to=page, icon=icon, key=f'go-{page}')
            for page, (title, icon) in PAGES.items()
        ),
        MenuSeparator(),
        MenuItem(t('Sidebar'), Sonare.toggle_sidebar, shortcut=hint('sidebar'), key='sidebar'),
        MenuItem(t('Light theme'), Sonare.choose_theme, value='light', key='theme-light'),
        MenuItem(t('Dark theme'), Sonare.choose_theme, value='dark', key='theme-dark'),
        MenuItem(t('System theme'), Sonare.choose_theme, value='system', key='theme-system'),
        MenuSeparator(),
        item('zoom-in', t('Zoom in'), Sonare.zoom, 'zoom-in', 'zoom_in', value=1),
        item('zoom-out', t('Zoom out'), Sonare.zoom, 'zoom-out', 'zoom_out', value=-1),
        item('zoom-reset', t('Actual size'), Sonare.zoom, 'scan-search', 'zoom_reset', value=0),
        MenuSeparator(),
        item('fullscreen', t('Full screen'), DeskState.toggle_fullscreen, 'maximize', 'fullscreen'),
        MenuCheck(t('Always on top'), s.desk.on_top, DeskState.set_on_top, icon='pin'),
    ]


def call_menu(s: Sonare) -> list[MenuEntry]:
    account = next((v.account for v in s.accounts if v.account.id == s.outgoing), None)
    direct = (
        s.outgoing == DIRECT or account is None
    )  # DND and Auto belong to the account, not the call
    return [
        item('phone', t('Open the phone'), DeskState.toggle_dialer, 'phone', 'phone'),
        item('redial', t('Redial the last'), Sonare.redial, 'rotate-ccw', 'redial'),
        MenuItem(t('View the calls'), to='history', icon='history', key='go-history'),
        MenuSeparator(),
        *(live := call_items(s)),
        *([MenuSeparator()] if live else []),
        MenuCheck(
            t('Do not disturb'), account is not None and account.dnd, Sonare.set_outgoing_dnd,
            icon='bell-off', disabled=direct,
        ),
        MenuCheck(
            t('Auto answer'), account is not None and account.auto_answer,
            Sonare.set_outgoing_auto, icon='phone-incoming', disabled=direct,
        ),
        MenuCheck(t('Record'), s.auto_record, Sonare.set_auto_record, icon='circle-dot'),
    ]  # fmt: skip


def menubar(s: Sonare):
    return Menubar(
        MenubarMenu(t('File'), file_menu()),
        MenubarMenu(t('View'), view_menu(s)),
        MenubarMenu(t('Call'), call_menu(s)),
        MenubarMenu(
            t('Help'),
            [
                item(
                    'shortcuts', t('Shortcuts'), DeskState.show_shortcuts, 'keyboard', 'shortcuts'
                ),
                item('check-updates', t('Check for updates'), check_updates, 'refresh-cw'),
                item('about', t('About Sonare'), DeskState.show_about, 'info'),
            ],
        ),
        label=t('Menu'),
        key='menubar',
    )


def about_rows() -> dict[str, str]:
    return {
        'Sonare': __version__,
        'simple-phone': version('simple-phone'),
        'Python': platform.python_version(),
        t('System'): f'{platform.system()} {platform.release()}',
        t('Data folder'): str(data_dir()),
    }


def dialogs(s: Sonare):
    yield Dialog(
        DescriptionList(about_rows(), key='about-rows'),
        Button(
            t('Open data folder'),
            icon='external-link',
            variant='outline',
            size='sm',
            on_click=DeskState.open_data,
            key='about-data',
        ),
        open=s.desk.about,
        size='lg',
        on_change=DeskState.set_about,
        title=t('About Sonare'),
        description=t('SIP softphone for testing and answering calls.'),
        key='about',
    )
    with Dialog(
        open=s.desk.shortcuts, on_change=DeskState.set_shortcuts, title=t('Shortcuts'), size='xl'
    ):
        if s.desk.shortcuts:
            yield Shortcuts(shortcuts(), key='shortcuts')
