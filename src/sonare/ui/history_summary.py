"""A call's summary as plain text, to paste into a ticket or a conversation."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from sonare.diagnostics import timing
from sonare.fmt import clock, measured, party
from sonare.i18n import t

if TYPE_CHECKING:
    from sonare.state import Sonare
    from sonare.ui.history_detail import Shown


def summary_text(s: Sonare, x: Shown) -> str:
    """Who, account, direction, start, duration, result and quality; unmeasured is omitted."""
    r, call = x.record, x.call
    last = x.rtp[-1] if x.rtp else None
    if r is not None:
        base = r
        account, seconds = r.account_label, r.duration
        result = f'{r.code} {r.reason}'.strip() if r.code is not None else ''
        codec, mos = (last.codec if last else r.codec), (last.mos if last else r.mos)
    elif call is not None:
        base = call
        account = s.label_of(call.account_id)
        seconds = s.now - call.answered_at if call.answered_at is not None else 0.0
        result = f'{call.code} {call.reason}'.strip() if call.code else call.state
        codec, mos = (last.codec, last.mos) if last else (None, None)
    else:
        return ''
    started = time.strftime('%d/%m/%Y %H:%M:%S', time.localtime(base.started_at))
    lines = [
        (t('From') if base.incoming else t('To'), party(x.remote)),
        (t('Account'), account),
        (t('Direction'), t('Received') if base.incoming else t('Outgoing')),
        (t('Home'), started),
        (t('Duration'), clock(seconds)),
        (t('Result'), result),
        ('Codec', codec or ''),
        ('MOS', measured(mos, digits=2)),
        ('Jitter', measured(last.rx_jitter_ms if last else None, ' ms')),
        (t('Loss'), measured(last.rx_loss_pct if last else None, ' %')),
        ('PDD', measured(timing.pdd(x.sip, x.record), ' s', digits=2)),
        (t('Ended by'), timing.ended_by(x.sip, x.record)),
        ('Call-ID', base.call_id),
    ]
    return '\n'.join(f'{name}: {value}' for name, value in lines if value not in ('', '—'))
