"""Calculators: bandwidth per codec and trunks for a traffic load (Erlang B)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import Alert, Button, Card, DescriptionList, Grid, Input, Row, Select, Stat, Switch, Text

from sonare.fmt import measured
from sonare.i18n import t
from sonare.tools.state import ToolsState

if TYPE_CHECKING:
    from sonare.state import Sonare

# codec -> payload bit rate in kbit/s (Opus: the usual voice rate; it is variable)
CODECS = {
    'G.711 (PCMA/PCMU)': 64.0,
    'G.722': 64.0,
    'G.726-32': 32.0,
    'G.729': 8.0,
    'GSM': 13.0,
    'iLBC': 15.2,
    'Opus': 24.0,
}
# the static RTP payload types of RFC 3551; the others are negotiated in the SDP
PAYLOAD_TYPES = {
    'G.711 (PCMA/PCMU)': '8/0',
    'G.722': '9',
    'G.726-32': '96+',
    'G.729': '18',
    'GSM': '3',
    'iLBC': '96+',
    'Opus': '96+',
}
PTIMES = ('10', '20', '30', '40', '60')
IP_UDP_RTP = 20 + 8 + 12  # bytes of header on every packet
ETHERNET = 18  # header and frame check, without preamble
SRTP_TAG = 10  # the HMAC-SHA1-80 authentication tag
MAX_TRUNKS = 10_000


def packet_kbps(rate: float, ptime_ms: int, *, srtp: bool = False) -> tuple[float, float]:
    """One direction of one call, in kbit/s: at the IP level and on Ethernet."""
    payload = rate * 1000 / 8 * ptime_ms / 1000 + (SRTP_TAG if srtp else 0)
    packets = 1000 / ptime_ms
    ip = (payload + IP_UDP_RTP) * 8 * packets / 1000
    return ip, (payload + IP_UDP_RTP + ETHERNET) * 8 * packets / 1000


def erlangs(calls_per_hour: float, seconds: float) -> float:
    return calls_per_hour * seconds / 3600


def blocking(load: float, trunks: int) -> float:
    """Erlang B: the share of calls refused with this load on this many trunks."""
    b = 1.0
    for m in range(1, trunks + 1):
        b = load * b / (m + load * b)
    return b


def trunks_for(load: float, target: float) -> int | None:
    """The fewest trunks that keep blocking at or under `target` (a fraction)."""
    if load <= 0 or not 0 < target < 1:
        return None
    b = 1.0
    for m in range(1, MAX_TRUNKS + 1):
        b = load * b / (m + load * b)
        if b <= target:
            return m
    return None


def _number(text: str) -> float | None:
    try:
        value = float(text.replace(',', '.'))
    except ValueError:
        return None
    return value if value > 0 else None


def run_button() -> Button:
    return Button(
        t('Calculate'), icon='play', variant='primary', key='calc-run',
        on_click=ToolsState.run_calc,
    )  # fmt: skip


def problem(text: str) -> Alert:
    """What to fix in the fields, after asking for the result."""
    return Alert(text, tone='destructive', key='calc-error')


def bandwidth(s: Sonare):
    ts = s.tools
    with Card(pad=3, title=t('Bandwidth per codec'), key='calc-bandwidth'):
        with Row(gap=2, align='end', wrap=True):
            yield Select(
                ToolsState.calc_codec, [(c, c) for c in CODECS], label='Codec', key='calc-codec'
            )
            yield Select(
                ToolsState.calc_ptime, [(p, f'{p} ms') for p in PTIMES], label=t('Packet time'),
                key='calc-ptime',
            )  # fmt: skip
            yield Input(
                ts.calc_calls, label=t('Simultaneous calls'), key='calc-calls',
                on_submit=ToolsState.run_calc,
            )  # fmt: skip
            yield Switch(ToolsState.calc_srtp, 'SRTP', key='calc-srtp')
            yield run_button()
        if not ts.calculated():
            return
        calls = _number(ts.calc_calls.value)
        if calls is None:
            yield problem(t('Type how many calls.'))
            return
        ip, eth = packet_kbps(CODECS[ts.calc_codec], int(ts.calc_ptime), srtp=ts.calc_srtp)
        with Grid(cols=3, gap=3):
            yield Stat(t('Per call, each way (IP)'), measured(ip, ' kbit/s'), size='sm')
            yield Stat(t('Per call, each way (Ethernet)'), measured(eth, ' kbit/s'), size='sm')
            total = measured(eth * calls / 1000, ' Mbit/s', 2)
            yield Stat(t('All calls, each way'), total, size='sm')
        yield Text(
            t('RTP only, without silence suppression; RTCP adds up to 5%.'), size='sm', muted=True
        )
    with Card(pad=3, title=t('All codecs at this packet time'), key='calc-codecs'):
        ptime = int(ts.calc_ptime)
        rows = {}
        for name, rate in CODECS.items():
            ip, eth = packet_kbps(rate, ptime, srtp=ts.calc_srtp)
            rows[name] = t(
                'payload type {pt} · {pps} packets/s · {ip} kbit/s IP · {eth} Ethernet',
                pt=PAYLOAD_TYPES[name], pps=measured(1000 / ptime, digits=0),
                ip=measured(ip), eth=measured(eth),
            )  # fmt: skip
        yield DescriptionList(rows)


def traffic(s: Sonare):
    ts = s.tools
    with Card(pad=3, title=t('Trunks for a load (Erlang B)'), key='calc-traffic'):
        with Row(gap=2, align='end', wrap=True):
            for field, label, key in (
                (ts.erl_calls, t('Calls in the busy hour'), 'erl-calls'),
                (ts.erl_secs, t('Average duration (s)'), 'erl-secs'),
                (ts.erl_block, t('Blocking accepted (%)'), 'erl-block'),
            ):
                yield Input(field, label=label, key=key, on_submit=ToolsState.run_calc)
            yield run_button()
        if not ts.calculated():
            return
        values = [_number(f.value) for f in (ts.erl_calls, ts.erl_secs, ts.erl_block)]
        if None in values:
            yield problem(t('Fill the three fields with numbers above zero.'))
            return
        per_hour, seconds, percent = (v or 0 for v in values)
        load = erlangs(per_hour, seconds)
        needed = trunks_for(load, percent / 100)
        with Grid(cols=3, gap=3):
            yield Stat(t('Load'), measured(load, ' Erl', 2), size='sm')
            yield Stat(t('Trunks needed'), str(needed) if needed is not None else '—', size='sm')
            yield Stat(
                t('Blocking with them'),
                measured(None if needed is None else blocking(load, needed) * 100, ' %', 2),
                size='sm',
            )
