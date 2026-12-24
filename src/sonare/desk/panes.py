"""Two side-by-side panes with a draggable divider; the size is stored per page."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ardor import Button, Column, Input, PageHeader, Resizable, Row, Separator, Text

from sonare.desk import layout
from sonare.desk.state import DeskState

if TYPE_CHECKING:
    from sonare.state import Sonare

# page content width (without the sidebar): ~1000px window with the sidebar open
STACK_BELOW = '53rem'


def panes(
    s: Sonare, page: str, cls: str = '', stack_below: str = STACK_BELOW, **props: Any
) -> Resizable:
    """Use with `with`; `page` is a key of `layout.PANES`. Narrower than `stack_below`, Ardor
    stacks the panes and drops the divider (the `stacked` class leaves the rest to the page CSS).
    """
    return Resizable(
        sizes=list(s.desk.panes[page]),
        minimum=list(layout.PANES[page][1]),
        with_handle=True,
        stack_below=stack_below,
        cls=f'panes {cls}'.strip(),
        key=f'panes-{page}',
        **props,
    ).on('change', DeskState.resize, page)


def page_top(title: str, *actions: Any, description: str, **props: Any):
    """The top of every page: title, description, actions at the right and a line below."""
    yield PageHeader(title, *actions, description=description, cls='page-top', **props)
    yield Separator()


def nav_button(label: str, icon: str, *, chosen: bool, **props: Any) -> Button:
    """One entry of the side menu (`st-nav`) of Settings and Tools."""
    return Button(
        label,
        icon=icon,
        variant='secondary' if chosen else 'ghost',
        justify='start',
        width='100%',
        aria_current='page' if chosen else None,
        **props,
    )


def list_head(search: Any, placeholder: str, count: str, extra: Any = None, *, key: str):
    """The top of a pane's list: search, then the total and a filter. Same on every page."""
    with Column(gap=2, pad='1rem 1rem 0.5rem'):
        yield Input(
            search,
            placeholder=placeholder,
            type='search',
            icon='search',
            clearable=True,
            key=key,
        )
        with Row(gap=2, align='center', justify='between'):
            yield Text(count, size='xs', muted=True, truncate=True)
            if extra is not None:
                yield extra
    yield Separator()
