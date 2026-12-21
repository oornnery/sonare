import json


def test_theme_button_opens_and_closes_the_panel(desk) -> None:
    desk.ui.change('theme', True)
    assert desk.ui.state.look_open
    desk.ui.change('theme', False)
    assert not desk.ui.state.look_open


def test_choosing_in_the_panel_changes_and_saves_the_look(desk) -> None:
    desk.ui.change('look-panel', {'mode': 'dark', 'base': 'slate', 'radius': 0.0})
    assert desk.ui.state.prefs.look.base == 'slate'
    assert json.loads(desk.store.get('look'))['radius'] == 0.0
    assert desk.store.get('theme') == 'dark'
