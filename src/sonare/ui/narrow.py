"""The menu at the bottom of a narrow window: the main pages, the phone in the middle and More.

It is always drawn; `narrow.css` shows it under 48rem and hides the desktop bars there.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import (
    Button,
    Drawer,
    DropdownMenu,
    Element,
    Grid,
    NavItem,
    Row,
    Text,
    current_page,
)

from sonare import paths
from sonare.desk.state import DeskState
from sonare.i18n import t
from sonare.ui.commands import ALL_PAGES, profile_items

if TYPE_CHECKING:
    from sonare.state import Sonare

LEFT, RIGHT = ('home', 'history'), ('contacts',)
IN_MORE = tuple(page for page in ALL_PAGES if page not in LEFT + RIGHT)


def bottom_menu(s: Sonare, unread: int | str):
    """Outside the shell: it takes its own row, so it never covers a page."""
    with Element('nav', classes='bottom-nav', key='bottom-nav'):
        for page in LEFT:
            yield entry(s, page)
        yield NavItem(
            t('Phone'),
            icon='x' if s.desk.phone_here() else 'phone',
            active=s.desk.phone_here(),
            on_click=DeskState.toggle_phone,
            key='bottom-phone',
        )
        for page in RIGHT:
            yield entry(s, page)
        yield NavItem(
            t('More', ctx='menu'),
            icon='menu',
            active=not s.desk.phone_here() and current_page() in IN_MORE,
            on_click=DeskState.open_more,
            badge=unread,
            key='bottom-more',
        )


def entry(s: Sonare, page: str, badge: int | str = 0) -> NavItem:
    title, icon = ALL_PAGES[page]
    active = not s.desk.phone_here() and current_page() == page
    return NavItem(
        title,
        icon=icon,
        active=active,
        on_click=DeskState.visit,
        value=page,
        badge=badge,
        key=f'bottom-{page}',
    )


def more(s: Sonare, unread: int | str) -> Drawer:
    """The profile first, then the pages that do not fit in the bar."""
    profile = paths.active_profile()
    name = t('Default') if profile == paths.DEFAULT_PROFILE else profile
    return Drawer(
        Row(
            Text(t('Profile'), size='sm', muted=True, grow=True),
            DropdownMenu(name, items=profile_items(), align='end', key='more-profile'),
            align='center',
        ),
        Grid(
            *(entry(s, page, unread if page == 'messages' else 0) for page in IN_MORE),
            cols=3,
            gap=2,
            cls='more-pages',
        ),
        Button(
            t('About Sonare'),
            icon='info',
            variant='ghost',
            on_click=DeskState.show_about,
            key='more-about',
        ),
        open=DeskState.more,
        title='Sonare',
        content='full',
        key='more',
    )
