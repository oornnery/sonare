"""The script templates. Each becomes an editable, disabled copy."""

from __future__ import annotations

from dataclasses import dataclass

from sonare.automation.catalog import new_step as sd
from sonare.automation.model import Ask, Script, Step
from sonare.i18n import t


@dataclass(frozen=True)
class Template:
    id: str
    label: str
    help: str
    icon: str
    steps: tuple[Step, ...]
    inputs: tuple[Ask, ...] = ()


NUMBERS = Ask('numeros', t('Numbers'), many=True)
NUMBER = Ask('numero', t('Number'))


def _call(*middle: Step, value: str = '${numeros}') -> tuple[Step, ...]:
    return (sd('trigger'), sd('number', value=value), sd('dial'), *middle, sd('hangup'))


TEMPLATES = (
    Template('blank', t('Blank'), t('Start from scratch.'), 'plus', (sd('trigger'),)),
    Template('call', t('Call', ctx='verb'), t('Calls each number, one at a time.'),
             'phone-outgoing', _call(sd('wait', seconds='5')), (NUMBERS,)),
    Template('repeat', t('Repeat call'), t('Calls the same number several times.'),
             'repeat', (
        sd('trigger'), sd('number', value='${numero}'), sd('repeat', times='${vezes}'),
        sd('dial'), sd('wait', seconds='5'), sd('hangup'), sd('end'),
    ), (NUMBER, Ask('vezes', t('Times'), 'count', '5'))),
    Template('load', t('Load'), t('Many calls at once to one number.'), 'gauge', (
        sd('trigger'), sd('number', value='${numero}'),
        sd('repeat', times='${chamadas}', parallel='${simultaneas}', cps='2'),
        sd('dial'), sd('wait', seconds='10'), sd('quality'), sd('hangup'), sd('end'),
    ), (NUMBER, Ask('chamadas', t('Calls'), 'count', '10'),
        Ask('simultaneas', t('Simultaneous'), 'count', '5'))),
    Template('accounts', t('Call from several accounts'), t('Each account calls each number.'),
             'users', (
        sd('trigger'), sd('for_each', value='${contas}', var='conta', dial=''),
        sd('for_each', value='${numeros}', var='number'), sd('dial', account='${conta}'),
        sd('wait', seconds='5'), sd('hangup'), sd('end'), sd('end'),
    ), (Ask('contas', t('Accounts'), 'accounts'), NUMBERS)),
    Template('check_ivr', t('Validate IVR'), t('Calls, listens to the menu and presses an option.'),
             'headphones',
             _call(sd('expect_audio'), sd('send_dtmf', digits='${opcao}'),
                   sd('expect_audio', min_ms='400'), value='${numero}'),
             (NUMBER, Ask('opcao', t('Option'), 'text', '1'))),
    Template('check_mos', t('Validate MOS'), t('Calls each number and checks the quality.'),
             'activity', _call(sd('wait', seconds='15'), sd('quality', min_mos='${mos}')),
             (NUMBERS, Ask('mos', t('Minimum MOS'), 'text', '3.8', required=False))),
    Template(
        'measure', t('Measure numbers'),
        t(
            'Calls each number X times, stays on the line and shows the metrics and '
            'charts in the run Summary.'
        ),
        'chart-column', (
            sd('trigger'), sd('for_each', value='${numeros}', var='number', keep_going='1'),
            sd('repeat', times='${vezes}', keep_going='1'), sd('dial'),
            sd('wait', seconds='${segundos}'), sd('hangup'), sd('end'), sd('end'),
        ), (NUMBERS, Ask('vezes', t('Times per number'), 'count', '5'),
            Ask('segundos', t('Seconds on the line'), 'count', '15')),
    ),
    # runs on its own: the number stays in the step (inputs only apply when run from the button)
    Template('monitor', t('Monitor'), t('Calls every 15 min and warns if it fails.'), 'radar', (
        sd('trigger', mode='interval', every='15'), sd('number', value=''), sd('dial'),
        sd('wait', seconds='5'), sd('quality'), sd('hangup'),
    )),
    Template('ivr', t('Simulate IVR'), t('Answers and plays an options menu.'), 'workflow', (
        sd('trigger', mode='incoming'), sd('answer'),
        sd('menu', 'inicio', options='1:vendas, 2:suporte, 9:inicio'),
        sd('send_dtmf', 'vendas', digits='1'), sd('wait', seconds='2'), sd('goto', target='fim'),
        sd('send_dtmf', 'suporte', digits='2'), sd('wait', seconds='2'), sd('hangup', 'fim'),
    )),
)  # fmt: skip


def build(template_id: str, name: str = '') -> Script:
    """A fresh copy of the template (steps with new ids), disabled and unpinned."""
    tpl = next(item for item in TEMPLATES if item.id == template_id)
    steps = tuple(Step(s.kind, s.params, s.label) for s in tpl.steps)
    blank = tpl.id == 'blank'
    title = name.strip()[:80] or (t('New script') if blank else tpl.label)
    return Script(title, steps, description='' if blank else tpl.help, inputs=tpl.inputs)
