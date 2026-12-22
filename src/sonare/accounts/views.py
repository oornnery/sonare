"""The Accounts page: the list with search and filters, and the editor of one account."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import (
    Badge,
    Button,
    Card,
    Column,
    DropdownMenu,
    Empty,
    Input,
    MenuItem,
    MenuSeparator,
    Row,
    Select,
    Switch,
    Text,
    ToggleGroup,
)

from sonare.accounts import bulk, editor
from sonare.desk.panes import page_top
from sonare.i18n import t
from sonare.state import Sonare

if TYPE_CHECKING:
    from sonare.accounts.handlers import AccountView

KIND_LABELS = {'register': t('Register'), 'ip': t('By IP'), 'local': t('Local')}
STATE_WORDS = {
    'registered': t('registered'),
    'ready': t('ready'),
    'connecting': t('connecting'),
    'failed': t('failed'),
    'off': t('off', ctx='fem'),
}
DOT = {
    'registered': 'success',
    'ready': 'success',
    'connecting': 'warning',
    'failed': 'destructive',
}
HOLLOW = {'background': 'transparent', 'box-shadow': 'inset 0 0 0 1px currentColor'}
SELECTED = {'background': 'var(--muted)'}  # a picked row: neutral fill only
TABS = (
    ('all', t('All')),
    ('ready', t('Ready')),
    ('failed', t('Failed')),
    ('off', t('Disabled')),
)
DESCRIPTION = t(
    'PBX extension (Register), IP trunk or Local account for tests. Click an '
    "account's name to edit."
)


def _in_tab(view: AccountView, tab: str) -> bool:
    a = view.account
    match tab:
        case 'ready':
            return a.enabled and view.status in ('registered', 'ready')
        case 'failed':
            return a.enabled and view.status == 'failed'
        case 'off':
            return not a.enabled
        case _:
            return True


def _kind_ok(s: Sonare, view: AccountView, kind: str) -> bool:
    a = view.account
    match kind:
        case 'nopass':
            return needs_password(s, view)
        case 'dnd':
            return a.dnd
        case 'all':
            return True
        case _:
            return a.kind == kind


def needs_password(s: Sonare, view: AccountView) -> bool:
    """A Registration account with no password in the session or the vault: REGISTER will fail."""
    return view.account.register and view.account.id not in s.passwords


def visible(s: Sonare) -> list[AccountView]:
    words = s.account_search.value.strip().lower().split()
    found = []
    for view in s.accounts:
        a = view.account
        hay = f'{a.label} {a.id} {a.user} {a.server} {a.description} {KIND_LABELS[a.kind]}'.lower()
        if (
            all(w in hay for w in words)
            and _in_tab(view, s.account_tab)
            and _kind_ok(s, view, s.account_kind)
        ):
            found.append(view)
    return found


def page(s: Sonare):
    if s.form.open:
        yield from editor.page(s)
        return
    with Column(gap=4):
        yield from page_top(t('Accounts'), *header_actions(s), description=DESCRIPTION)
        if not s.accounts:
            yield Empty(
                Button(t('Add account'), icon='plus', on_click=Sonare.new_account),
                icon='users',
                title=t('No account'),
                description=t(
                    'Add the PBX extension (Register), an IP trunk or a Local '
                    'account for tests. Without an account, Sonare calls an IP '
                    'or a URI directly.'
                ),
            )
            return
        yield filters(s)
        shown = visible(s)
        if not shown:
            yield Empty(
                Button(
                    t('Clear filter'),
                    variant='outline',
                    on_click=Sonare.clear_account_filter,
                ),
                icon='search-x',
                title=t('No account matches this filter'),
                description=t('Change the search, tab or type.'),
            )
            return
        yield from bulk.toolbar(s, shown)
        yield from bulk.dialog(s)
        with Column(gap=2):
            for view in shown:
                yield row(s, view)


def header_actions(s: Sonare):
    any_dnd = any(v.account.dnd for v in s.accounts)
    all_dnd = bool(s.accounts) and all(v.account.dnd for v in s.accounts)
    yield DropdownMenu(
        trigger_icon='ellipsis',
        align='end',
        key='accounts-menu',
        items=[
            MenuItem(
                t('Do not disturb on all accounts'),
                Sonare.dnd_all,
                value=True,
                disabled=all_dnd or not s.accounts,
            ),
            MenuItem(
                t('Turn off do not disturb on all'),
                Sonare.dnd_all,
                value=False,
                disabled=not any_dnd,
            ),
            MenuSeparator(),
            MenuItem(t('Import accounts (JSON)...'), Sonare.import_accounts, icon='upload'),
            MenuItem(
                t('Export accounts, without passwords...'),
                Sonare.export_accounts,
                icon='download',
                disabled=not s.accounts,
            ),
        ],
    )
    yield Button(t('New account'), icon='plus', variant='primary', on_click=Sonare.new_account)


def filters(s: Sonare):
    counts = {tab: sum(1 for v in s.accounts if _in_tab(v, tab)) for tab, _ in TABS}
    nopass = sum(1 for v in s.accounts if needs_password(s, v))
    dnd = sum(1 for v in s.accounts if v.account.dnd)
    kinds = [('all', t('All types')), *KIND_LABELS.items()]
    kinds += [
        ('nopass', t('No password · {n}', n=nopass)),
        ('dnd', t('Do not disturb · {n}', n=dnd)),
    ]
    with Row(gap=2, align='center', wrap=True):  # search first, its filters after, like Logs
        yield Input(
            s.account_search,
            placeholder=t('Search account'),
            type='search',
            icon='search',
            key='account-search',
            width='320px',
        )
        yield ToggleGroup(
            Sonare.account_tab,
            [(tab, f'{label} {counts[tab]}' if counts[tab] else label) for tab, label in TABS],
            required=True,
            key='account-tab',
        )
        yield Select(Sonare.account_kind, kinds, key='account-kind', width='180px')


def _detail(view: AccountView) -> str:
    a = view.account
    if not a.enabled:
        return t('disabled')
    text = STATE_WORDS.get(view.status, '…')
    if view.status == 'failed' and view.detail:
        text = t('failed: {detail}', detail=view.detail)
    if a.monitor:
        text += f' · {view.options}' if view.options else t(' · OPTIONS: waiting')
    elif view.options:
        text += f' · {view.options}'
    return text


def status_dot(view: AccountView) -> Text:
    """The list status dot: filled and colored when active, a ring when disabled."""
    if view.account.enabled:
        return Text('', cls=f'ui-dot {DOT.get(view.status, "")}'.strip())
    return Text('', cls='ui-dot', muted=True, css=HOLLOW)


def row(s: Sonare, view: AccountView):
    a = view.account
    picked = SELECTED if a.id in s.bulk.selected else None
    with Card(pad=3, key=f'account-{a.id}', cls='acc-card', css=picked), Row(gap=3, align='center'):
        yield bulk.checkbox(s, a)
        with Column(gap=1, grow=True):
            with Row(gap=2, align='center'):
                yield status_dot(view)
                yield Button(
                    a.label,
                    variant='link',
                    size='sm',
                    on_click=Sonare.edit_account,
                    value=a.id,
                    key=f'edit-{a.id}',
                )
                yield Badge(KIND_LABELS[a.kind], tone='outline')
                yield Badge(s.prefs.saved.transport.upper(), tone='outline')
                if s.outgoing == a.id:
                    yield Badge(t('Default'), tone='secondary')
                if a.dnd and a.enabled:
                    yield Badge(t('Do not disturb'), tone='warning')
                if needs_password(s, view):
                    yield Badge(t('No password'), tone='destructive')
                if a.monitor:
                    yield Badge('OPTIONS', tone='outline')
            where = f'{a.user}@{a.server}:{a.port}' + (
                t(' · local {local}', local=view.local) if view.local else ''
            )
            yield Text(where, size='xs', muted=True, mono=True, truncate=True)
            yield Text(_detail(view), size='xs', muted=True, key=f'state-{a.id}')
            if a.description:
                yield Text(a.description, size='xs', muted=True)
        yield from row_actions(s, view)


def row_actions(s: Sonare, view: AccountView):
    a = view.account
    off = not a.enabled
    yield Button(
        t('Test'),
        icon='activity',
        variant='outline',
        size='sm',
        key=f'test-{a.id}',
        tooltip=t('REGISTER again and an OPTIONS to the server'),
        on_click=Sonare.test_account,
        value=a.id,
        disabled=off or s.engine != 'running',
    )
    yield Button(
        icon='bell-off' if a.dnd else 'bell',
        variant='ghost',
        size='sm',
        key=f'dnd-{a.id}',
        tooltip=(
            t('Do not disturb is on: rejects incoming calls (486)')
            if a.dnd
            else t('Do not disturb on this account')
        ),
        on_click=Sonare.toggle_dnd,
        value=a.id,
        disabled=off,
    )
    yield Switch(
        a.enabled,
        aria_label=t('Account on'),
        on_change=Sonare.toggle_account,
        value=a.id,
        key=f'enabled-{a.id}',
    )
    yield DropdownMenu(
        trigger_icon='ellipsis', align='end', key=f'menu-{a.id}', items=menu_items(s, view)
    )


def menu_items(s: Sonare, view: AccountView) -> list[MenuItem | MenuSeparator]:
    """The "…" menu of an account. The order is the tests' contract (item:N)."""
    a = view.account
    off = not a.enabled
    return [
        MenuItem(t('Edit'), Sonare.edit_account, value=a.id, icon='pencil'),
        MenuItem(t('Test'), Sonare.test_account, value=a.id, disabled=off),
        MenuItem(
            t('Turn off do not disturb') if a.dnd else t('Do not disturb'),
            Sonare.toggle_dnd,
            value=a.id,
            disabled=off,
        ),
        MenuSeparator(),
        MenuItem(
            t('Already the default') if s.outgoing == a.id else t('Use as default'),
            Sonare.choose_outgoing,
            value=a.id,
            disabled=off or s.outgoing == a.id,
        ),
        MenuItem(
            t('Duplicate (the copy starts disabled)'),
            Sonare.duplicate_account,
            value=a.id,
            icon='copy',
        ),
        MenuItem(
            t('Register now'),
            Sonare.register,
            value=a.id,
            disabled=off or not a.register,
        ),
        MenuItem(
            t('Remove the registration'),
            Sonare.unregister,
            value=a.id,
            disabled=off or view.status != 'registered',
        ),
        MenuSeparator(),
        MenuItem(
            t('Delete'),
            Sonare.ask_delete_account,
            value=a.id,
            icon='trash-2',
            destructive=True,
        ),
    ]
