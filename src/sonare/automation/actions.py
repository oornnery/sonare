"""What each step type does. Each action receives the run branch and the already resolved and
checked parameters, and returns the step detail. Fails with `StepError`."""

from __future__ import annotations

import asyncio
import contextlib
import os
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import TYPE_CHECKING, Any

from simple_phone import CallFailed
from simple_phone.media import rms, save_wav, tone

from sonare import voice
from sonare.automation.context import Ctx, StepError
from sonare.automation.model import MAX_SECONDS, split_list
from sonare.automation.summary import CallRow
from sonare.fmt import num, pct, plain, secs
from sonare.i18n import t
from sonare.runtime import rt
from sonare.settings import webhooks
from sonare.settings.webhooks import check_secret
from sonare.telephony import dialplan

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

BEEP_HZ, BEEP_S, GAP_S = 1000, 0.25, 0.15


def _num(text: str, label: str) -> float:
    try:
        return float(text.replace(',', '.'))
    except ValueError:
        raise StepError(t('{label}: {text!r} is not a number', label=label, text=text)) from None


def condition(v: dict[str, str]) -> bool:
    left, right, op = v['left'], v['right'], v['op']
    if op == 'igual':
        return left == right
    if op == 'diferente':
        return left != right
    if op == 'contém':
        return right.lower() in left.lower()
    a, b = _num(left, t('If')), _num(right, t('If'))
    return a > b if op == 'maior' else a < b


async def number(ctx: Ctx, v: dict[str, str]) -> str:
    try:
        found = tuple(dialplan.normalize(n) for n in split_list(v['value']))
    except ValueError as exc:
        raise StepError(str(exc)) from None
    if not found:
        raise StepError(t('no number'))
    if len(found) > 1 and v['each'] != '1':
        raise StepError(t('{n} numbers with Repeat for each number off', n=len(found)))
    ctx.numbers, ctx.number = found, found[0]
    return ', '.join(found)


async def dial(ctx: Ctx, v: dict[str, str]) -> str:
    run = ctx.run
    await ctx.hangup()
    ctx.failed = False
    if not ctx.number:
        raise StepError(t('no number (the Number step is missing)'))
    account = v['account'] or run.script.account or run.account
    phone = run.phone(account)
    target = run.destination(ctx.number)
    run.take_slot()
    if any(s.kind == 'amd' for s in run.steps) and account not in run.amd:
        run.amd[account] = (phone, bool(getattr(phone.settings, 'amd', False)))
        await phone.configure(amd=True)  # the detector is born with the call
    headers = dict(_header(line) for line in v['headers'].splitlines() if ':' in line)
    ctx.row = run.add_row(CallRow(len(run.rows) + 1, target, account))
    call = await phone.dial(target, headers=headers or None)
    run.live.mark(call.ref)
    run.opened.append(call)
    ctx.call, ctx.account = call, account
    return await _answered(
        ctx, call, int(_num(v['expect'], t('Response'))), _num(v['timeout'], t('Hold'))
    )


def _header(line: str) -> tuple[str, str]:
    name, _, value = line.partition(':')
    return name.strip(), value.strip()


async def _answered(ctx: Ctx, call: Any, expect: int, timeout: float) -> str:
    try:
        await call.answered(timeout=timeout)
    except CallFailed as exc:
        code = exc.code or call.code
        ctx.call = None
        if expect != 200 and code == expect:
            ctx.finish_row(call, call.report)
            return t('{code} as expected', code=code)
        ctx.failed = True
        ctx.finish_row(call, call.report)
        reason = exc.reason or call.reason or ''
        raise StepError(
            t('{code} {reason}, expected {expect}', code=code, reason=reason, expect=expect)
        ) from None
    if expect != 200:
        raise StepError(t('answered, expected {expect}', expect=expect))
    return f'{call.code or 200} · {ctx.number}'


async def answer(ctx: Ctx, v: dict[str, str]) -> str:
    call = ctx.need_call(t('Answer'))
    await asyncio.sleep(_num(v['delay'], t('After')))
    code = int(_num(v['code'], t('Code')))
    await call.answer(code)
    if code == 200:
        await call.answered()
    return str(code)


async def wait(ctx: Ctx, v: dict[str, str]) -> str:
    seconds = min(_num(v['seconds'], t('Seconds')), MAX_SECONDS)
    await asyncio.sleep(seconds)
    return plain(seconds, ' s')


async def set_var(ctx: Ctx, v: dict[str, str]) -> str:
    ctx.vars[v['name']] = v['value']
    return f'${{{v["name"]}}} = {v["value"]}'


async def notify(ctx: Ctx, v: dict[str, str]) -> str:
    notifier = rt().notifier
    shown = notifier is not None and notifier.message(v['title'], v['text'])
    return v['text'][:60] if shown else t('no notifications here: {text}', text=v['text'][:60])


async def webhook(ctx: Ctx, v: dict[str, str]) -> str:
    hook = webhooks.Webhook(id='script', url=v['url'], secret=check_secret(v['secret']))
    data = {'script': ctx.run.script.name, 'number': ctx.number, 'text': v['text']}
    try:
        req = webhooks.request(hook, 'script.webhook', data, ctx.vars)
        answer = await asyncio.to_thread(_post, req)
    except (OSError, ValueError) as exc:
        raise StepError(str(exc)) from exc
    return answer


def _post(req: Any) -> str:
    # the URL went through check_url in webhooks.request: http and https only
    try:
        with urllib.request.urlopen(req, timeout=webhooks.TIMEOUT_S) as answer:  # noqa: S310  # nosec B310
            return f'{answer.status} {answer.reason}'
    except urllib.error.HTTPError as exc:
        raise StepError(f'{exc.code} {exc.reason}') from exc


async def hold(ctx: Ctx, v: dict[str, str]) -> str:
    call = ctx.need_call(t('Hold'))
    await call.hold()
    seconds = _num(v['seconds'], t('Seconds'))
    if not seconds:
        return t('on hold')
    await asyncio.sleep(seconds)
    await call.unhold()
    return t('{time} on hold', time=plain(seconds, ' s'))


async def sip_request(ctx: Ctx, v: dict[str, str]) -> str:
    call = ctx.need_call(v['method'])
    body = v['body'].replace('\\n', '\r\n').replace('\r\r', '\r')
    found = await call.request(v['method'], body, content_type=v['content_type'], timeout=10)
    want = int(_num(v['expect'], t('Response')))
    if found.code != want:
        raise StepError(
            t('{code} {reason}, expected {want}', code=found.code, reason=found.reason, want=want)
        )
    return f'{v["method"]} → {found.code} {found.reason}'


async def send_dtmf(ctx: Ctx, v: dict[str, str]) -> str:
    await ctx.need_call(t('Send DTMF')).dtmf(v['digits'], v['method'])
    return f'{v["digits"]} · {v["method"]}'


async def expect_dtmf(ctx: Ctx, v: dict[str, str]) -> str:
    call = ctx.need_call(t('Wait for DTMF'))
    want = v['digits']
    got = str(await call.gather(len(want) or None, timeout=_num(v['timeout'], t('Hold')),
                                finish_on=v['finish_on'] or None))  # fmt: skip
    if want and got != want:
        raise StepError(t('expected {want}, received {got}', want=want, got=got or t('nothing')))
    return got or '—'


async def amd(ctx: Ctx, v: dict[str, str]) -> str:
    found = await ctx.need_call('AMD').amd(timeout=_num(v['timeout'], t('Hold')))
    if ctx.row >= 0:
        ctx.run.update_row(ctx.row, amd=found.result)
    if v['expect'] and found.result != v['expect']:
        raise StepError(
            t(
                'expected {expect}, got {result} ({reason})',
                expect=v['expect'],
                result=found.result,
                reason=found.reason,
            )
        )
    return f'{found.result} · {found.reason}'


def _wav(path: str) -> Path:
    file = Path(path)
    if file.suffix.lower() != '.wav' or not file.is_file():
        raise StepError(t('file not found: {name}', name=file.name))
    return file


async def play(ctx: Ctx, v: dict[str, str]) -> str:
    file = _wav(v['wav'])
    await ctx.need_call(t('Play audio')).play(file)
    return file.name


async def quality(ctx: Ctx, v: dict[str, str]) -> str:
    stats = latest_stats(ctx.need_call(t('Quality')))
    if stats is None:
        return t('no RTP yet')
    min_mos, max_loss = _num(v['min_mos'], t('MOS')), _num(v['max_loss'], t('Loss'))
    if stats.mos is not None and stats.mos < min_mos:
        raise StepError(t('MOS {mos} below {limit}', mos=num(stats.mos), limit=plain(min_mos)))
    measured = stats.rx_packets + stats.rx_lost > 0
    if measured and stats.rx_loss_percent > max_loss:
        raise StepError(
            t(
                'loss {loss} above {limit}',
                loss=pct(stats.rx_loss_percent),
                limit=plain(max_loss, ' %'),
            )
        )
    loss = t('loss {loss}', loss=pct(stats.rx_loss_percent if measured else None))
    return f'MOS {num(stats.mos)} · {loss}'


def latest_stats(call: Any) -> Any:
    """The latest RTP stats (from the final report, or the last live sample)."""
    if call.report is not None and call.report.stats is not None:
        return call.report.stats
    samples = [e.stats for e in call.timeline if type(e).__name__ == 'Stats']
    return samples[-1] if samples else None


async def hangup(ctx: Ctx, v: dict[str, str]) -> str:
    call = ctx.need_call(t('Hang up'))
    report = await call.hangup()
    ctx.call = None
    ctx.finish_row(call, report)
    if v['expect_code'] and str(report.code) != v['expect_code']:
        raise StepError(
            t('ended {code}, expected {expect}', code=report.code, expect=v['expect_code'])
        )
    return f'{report.code or ""} {report.reason or ""}'.strip()


async def menu(ctx: Ctx, v: dict[str, str]) -> str:
    call = ctx.need_call(t('Menu (IVR)'))
    options = {}
    for part in v['options'].split(','):
        digit, _, label = part.strip().partition(':')
        if digit:
            options[digit.strip()] = label.strip()
    count = int(_num(v['digits'], t('Digits')))
    tries = max(1, int(_num(v['retries'], t('Attempts'))))
    with _prompt(v['wav']) as (prompt, length):
        for attempt in range(1, tries + 1):
            gather = asyncio.ensure_future(
                call.gather(count, timeout=length + _num(v['timeout'], t('Hold')), finish_on='#')
            )  # a digit during the audio already counts
            await call.play(prompt)
            got = str(await gather)
            if got in options:
                if v['save_as']:
                    ctx.vars[v['save_as']] = got
                ctx.goto = options[got]
                return f'{got} → {options[got]}' + (
                    t(' (attempt {attempt})', attempt=attempt) if attempt > 1 else ''
                )
            ctx.run.note(
                -1,
                'info',
                t(
                    'menu: {got}, attempt {attempt}/{tries}',
                    got=got or t('nothing'),
                    attempt=attempt,
                    tries=tries,
                ),
            )
    if v['fallback']:
        ctx.goto = v['fallback']
        return t('no option → {target}', target=v['fallback'])
    raise StepError(t('no valid option in {tries} attempts', tries=tries))


@contextlib.contextmanager
def _prompt(path: str):
    """The menu audio (the chosen one, or two beeps in a temp WAV) and its duration."""
    if path:
        file = _wav(path)
        with wave.open(str(file), 'rb') as audio:
            yield file, audio.getnframes() / audio.getframerate()
        return
    fd, name = tempfile.mkstemp(suffix='.wav', prefix='sonare-menu-')
    os.close(fd)
    try:
        beep, gap = tone(BEEP_HZ, BEEP_S), b'\0' * int(8000 * GAP_S) * 2
        save_wav(name, beep + gap + beep)
        yield Path(name), 2 * BEEP_S + GAP_S
    finally:
        Path(name).unlink(missing_ok=True)


async def goto(ctx: Ctx, v: dict[str, str]) -> str:
    ctx.goto = v['target']
    return f'→ {v["target"]}'


async def transfer(ctx: Ctx, v: dict[str, str]) -> str:
    call = ctx.need_call(t('Transfer'))
    target = ctx.run.destination(v['target'])
    await call.transfer(target)
    return f'REFER → {target}'


async def expect_audio(ctx: Ctx, v: dict[str, str]) -> str:
    call = ctx.need_call(t('Wait for audio'))
    need = _num(v['min_ms'], t('Minimum audio')) / 1000
    level = _num(v['level'], t('Level'))
    limit = _num(v['timeout'], t('Hold'))
    heard, started = 0.0, time.monotonic()
    with contextlib.suppress(TimeoutError):
        async with asyncio.timeout(limit):
            async for frame in call.audio():
                if rms(frame.pcm) >= level:
                    heard += frame.seconds
                    if heard >= need:
                        took = time.monotonic() - started
                        return t(
                            '{ms:.0f} ms of audio after {took}', ms=heard * 1000, took=secs(took)
                        )
    raise StepError(
        t('only {ms:.0f} ms above the level in {limit}', ms=heard * 1000, limit=plain(limit, ' s'))
    )


async def say(ctx: Ctx, v: dict[str, str]) -> str:
    call = ctx.need_call(t('Speak'))
    tts = await voice.speaker(ctx.run.live.prefs.tts_voice)
    if not await call.say(v['text'], tts=tts):
        raise StepError(t('the speech was cut: the call ended'))
    return f'"{v["text"][:40]}"'


async def listen(ctx: Ctx, v: dict[str, str]) -> str:
    call = ctx.need_call(t('Listen'))
    prefs = ctx.run.live.prefs
    stt = await voice.listener(prefs.stt_model, prefs.stt_language)
    text = await call.listen(_num(v['timeout'], t('Hold')), stt=stt)
    if v['save_as']:
        ctx.vars[v['save_as']] = text
    shown = f'"{text}"' if text else t('silence')
    if v['contains'] and not voice.heard(text, v['contains']):
        if v['miss']:
            ctx.goto = v['miss']
            return t('{shown}: no "{want}" → {target}', shown=shown, want=v['contains'],
                     target=v['miss'])  # fmt: skip
        raise StepError(t('expected "{want}", heard {shown}', want=v['contains'], shown=shown))
    return shown


ACTIONS: dict[str, Callable[[Ctx, dict[str, str]], Awaitable[str]]] = {
    'number': number, 'dial': dial, 'answer': answer, 'wait': wait, 'set_var': set_var,
    'hold': hold, 'sip_request': sip_request, 'send_dtmf': send_dtmf,
    'expect_dtmf': expect_dtmf, 'amd': amd, 'play': play, 'quality': quality,
    'hangup': hangup, 'menu': menu, 'goto': goto, 'transfer': transfer,
    'expect_audio': expect_audio, 'say': say, 'listen': listen, 'notify': notify,
    'webhook': webhook,
}  # fmt: skip
