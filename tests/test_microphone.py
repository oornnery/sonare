"""The microphone permission of macOS."""

import sys

import pytest

from sonare import microphone


class Devices:
    def __init__(self, status: int, answer: bool = False) -> None:
        self.status, self.answer, self.asked = status, answer, 0

    def authorizationStatusForMediaType_(self, media: str) -> int:  # noqa: N802
        assert media == 'soun'
        return self.status

    def requestAccessForMediaType_completionHandler_(self, _media, done) -> None:  # noqa: N802
        self.asked += 1
        done(self.answer)


@pytest.mark.parametrize(
    ('status', 'answer', 'asked', 'warned'),
    [(0, True, 1, False), (0, False, 1, True), (2, False, 0, True), (3, False, 0, False)],
)
def test_asks_once_and_warns_when_calls_would_be_silent(
    status, answer, asked, warned, monkeypatch, caplog
) -> None:
    devices = Devices(status, answer)
    monkeypatch.setattr(microphone, '_devices', lambda: devices)
    microphone.ask()
    assert devices.asked == asked
    assert ('calls send silence' in caplog.text) == warned


@pytest.mark.skipif(sys.platform != 'darwin', reason='the real framework')
def test_macos_answers_the_status() -> None:
    assert microphone.status() in range(4)
