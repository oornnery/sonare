"""The new-version notice: off by default, and only a well-formed newer tag counts."""

from __future__ import annotations

import http.server
import json
import threading
import time

import pytest

from sonare import updates
from sonare.telephony.models import UpdateFound


@pytest.mark.parametrize(
    ('tag', 'expected'),
    [('v0.0.13', True), ('v0.1.0', True), ('v0.0.12', False), ('v0.0.9', False), ('latest', False)],
)
def test_only_a_higher_version_tag_is_newer(tag: str, expected: bool) -> None:
    assert updates.newer(tag, '0.0.12') is expected


def serve(body: bytes) -> tuple[http.server.HTTPServer, str]:
    class Releases(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response_only(200)
            self.end_headers()
            self.wfile.write(body)

    server = http.server.HTTPServer(('127.0.0.1', 0), Releases)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f'http://127.0.0.1:{server.server_port}/'


def test_latest_builds_the_page_itself_and_ignores_the_link_in_the_answer() -> None:
    body = json.dumps({'tag_name': 'v99.0.0', 'html_url': 'https://evil.test/x'}).encode()
    server, url = serve(body)
    try:
        found = updates.latest(url)
    finally:
        server.shutdown()
    assert found == UpdateFound('99.0.0', f'{updates.REPO}/releases/tag/v99.0.0')


@pytest.mark.parametrize(
    'body', [b'not json', b'[]', b'{"tag_name": "v0.0.1"}', b'{"tag_name": 7}']
)
def test_latest_is_none_for_garbage_or_an_older_release(body: bytes) -> None:
    server, url = serve(body)
    try:
        assert updates.latest(url) is None
    finally:
        server.shutdown()


def test_check_is_off_by_default_and_a_found_release_shows_on_home(desk, monkeypatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr('webbrowser.open', opened.append)
    assert desk.state.desk.check_updates is False

    desk.emit(UpdateFound('99.0.0', 'https://example.test/release'))
    desk.ui.navigate('settings')
    desk.ui.navigate('home')
    desk.ui.click('alert-go-update')

    assert 'O Sonare 99.0.0 está disponível' in desk.ui.texts()
    assert opened == ['https://example.test/release']


def test_check_now_shows_the_result_in_place_even_with_the_switch_off(desk, monkeypatch) -> None:
    def ask(answer):
        def fetch():
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(updates, 'fetch', fetch)
        desk.ui.click('check-updates-now')
        for _ in range(100):  # the check runs in a thread and answers through the engine queue
            if not desk.engine.events.empty():
                break
            time.sleep(0.02)
        desk.emit()
        return desk.ui.texts()

    desk.ui.navigate('settings')
    desk.ui.click('section-general')
    assert desk.state.desk.check_updates is False
    assert 'Você já tem a versão mais recente (' in ''.join(ask(None))
    assert 'Não foi possível verificar. Tente de novo mais tarde.' in ask(OSError('offline'))
    assert 'O Sonare 99.0.0 está disponível' in ask(UpdateFound('99.0.0', 'https://x.test/r'))
    assert desk.ui.find('update-download')
    assert desk.state.desk.check_updates is False
