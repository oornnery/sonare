"""Takes the pictures of the README and the docs again: `uv run python tests/shots.py`.

The engine is the fake one of the tests and the data is made up, so nothing touches the network
or the user's folder. Linux with Qt.
"""

import json
import os
import random
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

# the language is read once, at the import
os.environ['SONARE_LANG'] = 'en'
os.environ['XDG_DATA_HOME'] = tempfile.mkdtemp()

from ardor.testing import Tester, capture
from ardor.tree import UNSET

from sonare import runtime
from sonare.app import build
from sonare.automation import store as scripts
from sonare.automation.templates import build as template
from sonare.diagnostics.state import DiagState
from sonare.settings import variables
from sonare.state import Sonare
from sonare.storage import Store
from sonare.telephony.models import (
    TRANSPORTS,
    Account,
    CallRecord,
    EngineStarted,
    RegistrationChanged,
    RtpSample,
    SipMsg,
)
from sonare.vault import Vault

SIMPLE_PHONE = version('simple-phone')
OUT = Path(__file__).parent.parent / 'docs' / 'images'
SIZE = (1440, 900)
PEER = 'sip:+15551340179@sip.example.com'
ACCOUNTS = (
    Account('a1', 'Support line', 'sip.example.com', '2001'),
    Account('a2', 'Sales', 'sip.example.com', '2002'),
    Account('a3', 'Lab trunk', 'pbx.example.net', 'lab-01'),
    Account('a4', 'Carrier test', 'sbc.example.org', '551155550100', register=False),
    Account('a5', 'Home office', 'voip.example.com', '3105'),
)
ENDS = [(200, 'OK')] * 15 + [(486, 'Busy Here')] * 3 + [(480, 'Temporarily Unavailable')] * 2
ENDS += [(404, 'Not Found'), (487, 'Request Terminated'), (503, 'Service Unavailable')]
VARIABLES = (
    ('server', 'text', 'sip.example.com'),
    ('ivr_number', 'text', '+15550100'),
    ('test_numbers', 'list', '+15550101\n+15550102\n+15550103'),
)
# file, page, look: the default accent keeps the Sonare icon white on dark
SHOTS = (
    ('home', 'home', 'dark', 'neutral', 'default'),
    ('history', 'history', 'dark', 'neutral', 'default'),
    ('scripts', 'automation', 'dark', 'neutral', 'default'),
    ('tools', 'tools', 'dark', 'neutral', 'default'),
    ('home-light', 'home', 'light', 'neutral', 'violet'),
    ('settings-blue', 'settings', 'dark', 'slate', 'blue'),
    ('scripts-green', 'automation', 'dark', 'stone', 'green'),
    ('accounts-orange', 'accounts', 'dark', 'neutral', 'orange'),
)


# a call refused by the trunk, as sngrep shows it
TRACE = """\
2026/12/22 10:00:00.100 192.0.2.10:5070 -> 198.51.100.20:5060
INVITE sip:+15550100@pbx.example.com SIP/2.0
CSeq: 1 INVITE

2026/12/22 10:00:00.142 198.51.100.20:5060 -> 192.0.2.10:5070
SIP/2.0 401 Unauthorized
CSeq: 1 INVITE

2026/12/22 10:00:00.150 192.0.2.10:5070 -> 198.51.100.20:5060
ACK sip:+15550100@pbx.example.com SIP/2.0
CSeq: 1 ACK

2026/12/22 10:00:00.162 192.0.2.10:5070 -> 198.51.100.20:5060
INVITE sip:+15550100@pbx.example.com SIP/2.0
CSeq: 2 INVITE

2026/12/22 10:00:00.205 198.51.100.20:5060 -> 192.0.2.10:5070
SIP/2.0 100 Trying
CSeq: 2 INVITE

2026/12/22 10:00:01.480 198.51.100.20:5060 -> 192.0.2.10:5070
SIP/2.0 503 Service Unavailable
CSeq: 2 INVITE

2026/12/22 10:00:01.488 192.0.2.10:5070 -> 198.51.100.20:5060
ACK sip:+15550100@pbx.example.com SIP/2.0
CSeq: 2 ACK
"""


def dialog(start: float) -> tuple[SipMsg, ...]:
    """A call from INVITE to BYE, as the ladder shows it."""
    steps = (
        (0.0, True, f'INVITE {PEER} SIP/2.0', 'INVITE', None, '1 INVITE'),
        (0.02, False, 'SIP/2.0 100 Trying', None, 100, '1 INVITE'),
        (0.48, False, 'SIP/2.0 180 Ringing', None, 180, '1 INVITE'),
        (6.1, False, 'SIP/2.0 200 OK', None, 200, '1 INVITE'),
        (6.12, True, f'ACK {PEER} SIP/2.0', 'ACK', None, '1 ACK'),
        (192.1, False, 'BYE sip:2001@192.0.2.10:5070 SIP/2.0', 'BYE', None, '7 BYE'),
        (192.12, True, 'SIP/2.0 200 OK', None, 200, '7 BYE'),
    )
    found = []
    for after, outgoing, first, method, code, cseq in steps:
        address = '192.0.2.10' if outgoing else '198.51.100.20'
        head = (
            f'{first}\r\nVia: SIP/2.0/UDP 192.0.2.10:5070;rport;branch=z9hG4bKPj7f3a\r\n'
            f'From: "Support line" <sip:2001@sip.example.com>;tag=8d1f\r\nTo: <{PEER}>;tag=c40e\r\n'
            f'Call-ID: demo-call@192.0.2.10\r\nCSeq: {cseq}\r\nUser-Agent: Sonare\r\n'
        )
        if cseq == '1 INVITE' and code in (None, 200):
            head += (
                f'Content-Type: application/sdp\r\n\r\nv=0\r\no=- 1 1 IN IP4 {address}\r\ns=-\r\n'
                f'c=IN IP4 {address}\r\nt=0 0\r\nm=audio 40000 RTP/AVP 8 101\r\n'
                'a=rtpmap:8 PCMA/8000\r\na=rtpmap:101 telephone-event/8000\r\n'
            )
        found.append(
            SipMsg(
                start + after,
                outgoing,
                '198.51.100.20:5060',
                'udp',
                first,
                method,
                code,
                cseq,
                'demo-call@192.0.2.10',
                head + '\r\n',
            )
        )
    return tuple(found)


def calls(store: Store) -> None:
    rnd = random.Random(7)  # noqa: S311  the same pictures every time
    now = time.time()
    midnight = time.mktime((*time.localtime(now)[:3], 0, 0, 0, 0, 0, -1))
    today = min(8 * 3600, max(now - midnight - 900, 0))
    for n in range(180):
        account = rnd.choice(ACCOUNTS)
        # the first ones are from today, the others spread over two weeks
        age = 900 + rnd.random() * today if n < 14 else rnd.random() ** 1.6 * 14 * 86400 + 4000
        start, wait = now - age, rnd.uniform(2, 11)
        code, reason = rnd.choice(ENDS)
        ok = code == 200
        talk = rnd.uniform(20, 600) if ok else 0.0
        peer = f'sip:+1555{rnd.randint(100, 199)}01{rnd.randint(0, 99):02d}@{account.server}'
        incoming = rnd.random() < 0.4
        store.add_call(
            CallRecord(
                f'd{n}',
                account.id,
                incoming,
                peer,
                start,
                start + wait if ok else None,
                start + wait + talk,
                talk,
                code,
                reason,
                call_id=f'demo-{n}',
                codec=rnd.choice(('PCMA', 'PCMU', 'opus', 'G722')) if ok else None,
                mos=min(4.5, round(rnd.gauss(4.25, 0.15), 2)) if ok else None,
                answer_time=wait if ok else None,
                account_label=account.label,
                pdd=None if incoming else rnd.uniform(0.4, 2.5),
                ended_by=rnd.choice(('local', 'remote')),
            )
        )


def traced_call(store: Store) -> None:
    """The newest call, with its SIP messages and RTP: the one the History picture opens."""
    start = time.time() - 240
    rtp = tuple(
        RtpSample(start + 7 + n * 5, 'PCMA', 250 * n, 0, 0.0, 2.1, 250 * n, 0, 1.8, 24.0, 4.38)
        for n in range(1, 37)
    )
    store.add_call(
        CallRecord(
            'demo',
            'a1',
            False,
            PEER,
            start,
            start + 6.1,
            start + 192.1,
            186.0,
            200,
            'OK',
            call_id='demo-call@192.0.2.10',
            codec='PCMA',
            mos=4.38,
            answer_time=6.1,
            account_label='Support line',
            pdd=0.48,
            ended_by='remote',
        ),
        dialog(start),
        rtp,
    )


def filled(mode: str, base: str, accent: str) -> Store:
    store = Store()
    for account in ACCOUNTS:
        store.save_account(account)
    calls(store)
    traced_call(store)
    for name, kind, value in VARIABLES:
        variables.save(store, variables.Variable(name, kind, ((variables.DEFAULT_ENV, value),)))
    scripts.create(store.db)
    for name in ('check_ivr', 'measure', 'monitor', 'ivr'):
        scripts.save(store.db, template(name))
    store.set('look', json.dumps({'mode': mode, 'base': base, 'accent': accent}))
    store.set('theme', mode)
    return store


def shot(name: str, page: str, mode: str, base: str, accent: str) -> None:
    from conftest import FakeEngine  # here: it asks for Portuguese, after the import above

    store, engine = filled(mode, base, accent), FakeEngine()
    folder, vault = Path(tempfile.mkdtemp()), Vault(persistent=False)
    for account in ACCOUNTS:  # no "No password" badge; it stays in memory
        vault.set(account.id, 'demo', remember=False)
    app = build(runtime.Runtime(store, vault, engine, recordings=folder))

    def ready(ui: Tester[Sonare]) -> None:
        engine.events.put(EngineStarted(('PCMA', 'PCMU', 'opus', 'G722'), SIMPLE_PHONE, TRANSPORTS))
        for account in ACCOUNTS:
            if account.register:
                engine.events.put(RegistrationChanged(account.id, 200, 'OK', True))
        ui.session.submit(ui.session.apply_handler, Sonare.pump).result()
        ui.navigate(page)
        if page == 'history':
            newest = store.calls(limit=1)[0]
            ui.session.submit(
                ui.session.apply_handler, DiagState.open_record, UNSET, newest.id
            ).result()
            ui.settle()
            ui.send('sip-0', 'h1')
        if page == 'tools':
            ui.change('tools-tabs', 'trace')
            ui.type('trace-input', TRACE)
        ui.settle()

    capture(app, OUT / f'{name}.png', size=SIZE, before=ready)
    print(name)


if __name__ == '__main__':
    for each in SHOTS:
        shot(*each)
