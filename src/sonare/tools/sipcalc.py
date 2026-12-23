"""The Calculators tab, and the ones for SIP work: MOS, retransmission timers, digest and subnet."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import (
    Button,
    Card,
    Column,
    DescriptionList,
    Element,
    Grid,
    Input,
    Row,
    Select,
    Stat,
    Text,
)

from sonare.fmt import measured, num, plain
from sonare.i18n import t
from sonare.tools import formulas
from sonare.tools.calc import bandwidth, problem, run_button, traffic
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
            for field, label, key in (
                (ts.mos_delay, t('One-way delay (ms)'), 'mos-delay'),
                (ts.mos_jitter, 'Jitter (ms)', 'mos-jitter'),
                (ts.mos_loss, t('Loss (%)'), 'mos-loss'),
            ):
                yield Input(field, label=label, key=key, on_submit=ToolsState.run_calc)
            yield run_button()
        if not ts.calculated():
            return
        values = [_amount(f.value) for f in (ts.mos_delay, ts.mos_jitter, ts.mos_loss)]
        if None in values:
            yield problem(t('Fill the three fields with numbers.'))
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
        with Row(gap=2, align='end', wrap=True):
            yield Input(
                ts.t1, label='T1 (ms)', key='timers-t1', width='140px',
                on_submit=ToolsState.run_calc,
            )  # fmt: skip
            yield run_button()
        if not ts.calculated():
            return
        t1 = _amount(ts.t1.value)
        if t1 is None or t1 == 0:
            yield problem(t('Type T1 in milliseconds; the default is 500.'))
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
            for field, label, key, example in (
                (ts.dg_user, t('User'), 'user', None),
                (ts.dg_realm, 'Realm', 'realm', None),
                (ts.dg_password, t('Password'), 'password', None),
                (ts.dg_method, t('Method'), 'method', None),
                (ts.dg_uri, 'URI', 'uri', 'sip:pbx.example.com'),
                (ts.dg_nonce, 'Nonce', 'nonce', None),
                (ts.dg_qop, 'qop', 'qop', 'auth'),
                (ts.dg_nc, 'nc', 'nc', None),
                (ts.dg_cnonce, 'cnonce', 'cnonce', None),
            ):
                yield Input(
                    field,
                    label=label,
                    type='password' if key == 'password' else 'text',
                    placeholder=example,
                    key=f'dg-{key}',
                    on_submit=ToolsState.run_calc,
                )
        with Row(gap=2, align='end', wrap=True):
            yield Select(
                ToolsState.dg_algorithm, ALGORITHMS, label=t('Algorithm'), key='dg-algorithm'
            )
            yield run_button()
        if not ts.calculated():
            return
        needed = (ts.dg_user, ts.dg_realm, ts.dg_password, ts.dg_method, ts.dg_uri, ts.dg_nonce)
        if not all(f.value.strip() for f in needed):
            yield problem(
                t('Fill user, realm, password, method, URI and nonce as they are in the trace.')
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
        with Row(gap=2, align='end', wrap=True):
            yield Input(
                ts.subnet, label=t('Address and prefix'), key='subnet-input', width='260px',
                on_submit=ToolsState.run_calc,
            )  # fmt: skip
            yield run_button()
        if not ts.calculated():
            return
        try:
            net = formulas.subnet(ts.subnet.value)
        except ValueError:
            yield problem(t('Use the form 192.168.1.10/24.'))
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


# name -> (label, icon, view); the names are those of `CALC_FIELDS`
CALCULATORS = {
    'bandwidth': (t('Bandwidth'), 'gauge', bandwidth),
    'traffic': (t('Trunks'), 'phone-call', traffic),
    'mos': ('MOS', 'activity', quality),
    'timers': (t('SIP timers'), 'timer', timers),
    'digest': ('Digest', 'key-round', digest),
    'subnet': (t('Subnet'), 'network', subnet),
}


def calculators_tab(s: Sonare):
    """One calculator at a time, picked at the left like the sections of Settings."""
    chosen = s.tools.calc
    with Element('div', classes='st-layout'):
        with Element('nav', classes='st-nav', style={'min-height': '0'}):
            for name, (label, icon, _) in CALCULATORS.items():
                yield Button(
                    label,
                    icon=icon,
                    variant='secondary' if name == chosen else 'ghost',
                    on_click=ToolsState.pick_calc,
                    value=name,
                    key=f'calc-pick-{name}',
                    justify='start',
                    width='100%',
                )
        with Column(gap=3, key=f'calc-{chosen}-pane', css={'min-width': '0'}):
            yield from CALCULATORS[chosen][2](s)
