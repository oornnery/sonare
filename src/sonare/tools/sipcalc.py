"""Calculators for SIP work: MOS for a given network, retransmission timers, digest and subnet."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import Card, DescriptionList, Grid, Input, Row, Select, Stat, Text

from sonare.fmt import measured, num, plain
from sonare.i18n import t
from sonare.tools import formulas
from sonare.tools.state import ToolsState

if TYPE_CHECKING:
    from sonare.state import Sonare

ALGORITHMS = [('MD5', 'MD5'), ('SHA-256', 'SHA-256')]
GOOD_MOS, FAIR_MOS = 4.0, 3.6


def _amount(text: str) -> float | None:
    """A number at or above zero; `None` for anything else."""
    try:
        value = float(text.replace(',', '.'))
    except ValueError:
        return None
    return value if value >= 0 else None


def quality(s: Sonare):
    ts = s.tools
    with Card(pad=3, title=t('MOS for a network (E-model)'), key='calc-mos'):
        with Row(gap=2, align='end', wrap=True):
            yield Select(
                ToolsState.mos_codec, [(c, c) for c in formulas.IMPAIRMENT], label='Codec',
                key='mos-codec',
            )  # fmt: skip
            yield Input(ts.mos_delay, label=t('One-way delay (ms)'), key='mos-delay')
            yield Input(ts.mos_jitter, label='Jitter (ms)', key='mos-jitter')
            yield Input(ts.mos_loss, label=t('Loss (%)'), key='mos-loss')
        values = [_amount(f.value) for f in (ts.mos_delay, ts.mos_jitter, ts.mos_loss)]
        if None in values:
            yield Text(t('Fill the three fields with numbers.'), size='sm', muted=True)
            return
        delay, jitter, loss = (v or 0.0 for v in values)
        r, score = formulas.mos(ts.mos_codec, delay, jitter, min(loss, 100.0))
        verdict = (
            t('good') if score >= GOOD_MOS else t('acceptable') if score >= FAIR_MOS else t('poor')
        )
        with Grid(cols=3, gap=3):
            yield Stat('MOS', num(score), size='sm', key='mos-value')
            yield Stat(t('R factor'), measured(r, digits=0), size='sm')
            yield Stat(t('Verdict'), verdict, size='sm')
        yield Text(
            t('An estimate: the jitter buffer is taken as twice the jitter.'), size='sm', muted=True
        )


def timers(s: Sonare):
    ts = s.tools
    with Card(pad=3, title=t('SIP timers over UDP'), key='calc-timers'):
        yield Input(ts.t1, label='T1 (ms)', key='timers-t1', width='140px')
        t1 = _amount(ts.t1.value)
        if t1 is None or t1 == 0:
            yield Text(t('Type T1 in milliseconds; the default is 500.'), size='sm', muted=True)
            return
        rows = {}
        for label, invite in ((t('INVITE sent again at'), True), (t('Other requests at'), False)):
            *again, timeout = formulas.retransmissions(t1, invite=invite)
            rows[label] = ' · '.join(plain(x / 1000) for x in again) + ' s'
            rows[t('Gives up (Timer B)') if invite else t('Gives up (Timer F)')] = plain(
                timeout / 1000, ' s'
            )
        yield DescriptionList(rows)


def digest(s: Sonare):
    ts = s.tools
    with Card(pad=3, title=t('Digest response (401 and 407)'), key='calc-digest'):
        with Grid(cols=3, gap=2):
            yield Input(ts.dg_user, label=t('User'), key='dg-user')
            yield Input(ts.dg_realm, label='Realm', key='dg-realm')
            yield Input(ts.dg_password, label=t('Password'), type='password', key='dg-password')
            yield Input(ts.dg_method, label=t('Method'), key='dg-method')
            yield Input(ts.dg_uri, label='URI', placeholder='sip:pbx.example.com', key='dg-uri')
            yield Input(ts.dg_nonce, label='Nonce', key='dg-nonce')
            yield Input(ts.dg_qop, label='qop', placeholder='auth', key='dg-qop')
            yield Input(ts.dg_nc, label='nc', key='dg-nc')
            yield Input(ts.dg_cnonce, label='cnonce', key='dg-cnonce')
        yield Select(ToolsState.dg_algorithm, ALGORITHMS, label=t('Algorithm'), key='dg-algorithm')
        needed = (ts.dg_user, ts.dg_realm, ts.dg_password, ts.dg_method, ts.dg_uri, ts.dg_nonce)
        if not all(f.value.strip() for f in needed):
            yield Text(
                t('Fill user, realm, password, method, URI and nonce as they are in the trace.'),
                size='sm',
                muted=True,
            )
            return
        response = formulas.digest(
            ts.dg_user.value.strip(), ts.dg_realm.value.strip(), ts.dg_password.value,
            ts.dg_method.value.strip().upper(), ts.dg_uri.value.strip(), ts.dg_nonce.value.strip(),
            qop=ts.dg_qop.value.strip(), nc=ts.dg_nc.value.strip(),
            cnonce=ts.dg_cnonce.value.strip(), algorithm=ts.dg_algorithm,
        )  # fmt: skip
        yield DescriptionList({'response': response})
        yield Text(
            t('Equal to the response in the Authorization header: the password is right.'),
            size='sm',
            muted=True,
        )


def subnet(s: Sonare):
    ts = s.tools
    with Card(pad=3, title=t('Subnet'), key='calc-subnet'):
        yield Input(ts.subnet, label=t('Address and prefix'), key='subnet-input', width='260px')
        try:
            net = formulas.subnet(ts.subnet.value)
        except ValueError:
            yield Text(t('Use the form 192.168.1.10/24.'), size='sm', muted=True)
            return
        yield DescriptionList(
            {
                t('Network'): net.network,
                t('Mask'): net.mask,
                'Broadcast': net.broadcast,
                t('Hosts'): f'{net.first} - {net.last} ({net.hosts})',
                t('Range'): t('private') if net.private else t('public'),
            }
        )


def sip_calculators(s: Sonare):
    yield from quality(s)
    yield from timers(s)
    yield from digest(s)
    yield from subnet(s)
