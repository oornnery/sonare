"""Everything about a call in one .zip, to attach to a ticket: always without credentials."""

from __future__ import annotations

import io
import json
import zipfile
from dataclasses import replace
from typing import TYPE_CHECKING

from sonare.diagnostics import export, pcap

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from sonare.journal import LogLine
    from sonare.telephony.models import CallRecord, Digit, RtpSample, SipMsg

AROUND_S = 5.0  # log lines kept before and after the call


def build(
    record: CallRecord,
    messages: Sequence[SipMsg],
    samples: Sequence[RtpSample],
    summary: str,
    logs: Iterable[LogLine],
    digits: Sequence[Digit] = (),
) -> bytes:
    """The .zip. The user's notes, tags and recording path are theirs and stay out."""
    first, last = record.started_at - AROUND_S, record.ended_at + AROUND_S
    during = [x for x in logs if first <= x.at <= last]
    shared = replace(record, notes='', tags='', recording='')
    report = export.report(shared, messages, samples, digits)
    files: dict[str, str | bytes] = {
        'summary.txt': summary + '\n',
        'report.json': json.dumps(report, ensure_ascii=False, indent=2),
    }
    if messages:
        files['ladder.txt'] = export.ladder_text(messages)
        files['sip-messages.txt'] = export.sip_text(messages)
        files['sip.pcap'] = pcap.sip_pcap(messages)
    if during:  # the log is of this session only: an older call has none
        files['log.txt'] = export.logs_text(during)
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return out.getvalue()
