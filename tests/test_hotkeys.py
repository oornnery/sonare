"""The Windows side of the global shortcuts, with a stand-in for its `user32`."""

import queue

import pytest

from sonare import hotkeys
from sonare.hotkeys import COMBOS, Hotkeys

WM_HOTKEY = 0x0312


class User32:
    def __init__(self, taken: int | None = None) -> None:
        self.taken, self.keys = taken, []
        self.messages: queue.SimpleQueue[int | None] = queue.SimpleQueue()

    def RegisterHotKey(self, _window, number: int, _modifiers, key: int) -> bool:  # noqa: N802
        self.keys.append(chr(key))
        return number != self.taken

    def GetMessageW(self, message, *_range) -> int:  # noqa: N802
        number = self.messages.get(timeout=5)
        if number is None:
            return 0
        message._obj.message, message._obj.wParam = WM_HOTKEY, number
        return 1

    def PostThreadMessageW(self, *_quit) -> None:  # noqa: N802
        self.messages.put(None)


@pytest.fixture
def windows(monkeypatch):
    def use(user32: User32) -> User32:
        monkeypatch.setattr('sys.platform', 'win32')
        monkeypatch.setattr(hotkeys, '_user32', lambda: user32)
        return user32

    return use


def test_a_windows_shortcut_queues_its_action(windows) -> None:
    user32, got = windows(User32()), queue.SimpleQueue()
    keys = Hotkeys(got.put)

    assert keys.start()
    for number in range(len(COMBOS)):
        user32.messages.put(number)

    assert [got.get(timeout=5) for _ in COMBOS] == [action for action, _ in COMBOS.values()]
    assert user32.keys == ['A', 'H', 'S']
    keys.stop()
    assert not keys.running


def test_a_shortcut_taken_by_another_program_is_reported(windows) -> None:
    windows(User32(taken=1))
    keys = Hotkeys(lambda action: None)

    assert not keys.start()
    assert not keys.running
