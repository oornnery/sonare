"""The numbers strip of the call detail: codec, quality, times and who ended it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ardor import Html

from sonare.diagnostics import timing
from sonare.fmt import measured
from sonare.i18n import t

if TYPE_CHECKING:
    from sonare.ui.history_detail import Shown


def metrics_row(x: Shown):
    last = x.rtp[-1] if x.rtp else None
    r = x.record
    digits = ''.join(digit for _, digit, _ in x.dtmf)
    cells = [
        ('Codec', (last.codec if last else (r.codec if r else None)) or '—'),
        ('MOS', measured(last.mos if last else (r.mos if r else None), digits=2)),
        ('Jitter', measured(last.rx_jitter_ms if last else None, ' ms')),
        ('RTT', measured(last.rtt_ms if last else None, ' ms')),
        (t('Loss'), measured(last.rx_loss_pct if last else None, ' %')),
        ('DTMF', digits or '—'),
    ]
    if r is not None:
        cells.append(('SIP', f'{r.code} {r.reason}' if r.code is not None else '—'))
        cells.append((t('Answered in'), measured(r.answer_time, ' s')))
    cells.append(('PDD', measured(timing.pdd(x.sip, r), ' s', digits=2)))
    items = [
        t'<div class="metric"><small>{name}</small><b>{value}</b></div>' for name, value in cells
    ]
    name, ended = t('Ended by'), timing.ended_by(x.sip, r) or '—'  # the longest: two columns
    items.append(t'<div class="metric wide"><small>{name}</small><b>{ended}</b></div>')
    return Html(t'<div class="hmetrics">{items}</div>', key='metrics')
