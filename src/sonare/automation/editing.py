"""The editor: the open script draft, with undo, redo, save and discard."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING

from ardor import Field, confirm, open_file, toast

from sonare.automation import store
from sonare.automation.catalog import KINDS, new_step
from sonare.automation.check import validate
from sonare.automation.fields import ScriptsData
from sonare.automation.model import MAX_CALLS, MAX_INPUTS, MAX_SECONDS, MAX_STEPS, Ask, var_name
from sonare.i18n import t
from sonare.runtime import rt

if TYPE_CHECKING:
    from collections.abc import Callable

    from sonare.automation.model import Script, Step

UNDO_DEPTH = 50
WAV_TYPES = (t('WAV audio (*.wav)'),)
LIMITS = {'max_seconds': (10, MAX_SECONDS), 'max_calls': (1, MAX_CALLS)}
ASK_FIELDS = frozenset({'label', 'name', 'kind', 'default', 'required', 'many'})


class EditMixin(ScriptsData):
    def open(self, script_id: str) -> None:
        found = self.stored(script_id)
        if found is None:
            return
        self.current, self.work, self.selected = script_id, found, ''
        self.past = self.ahead = ()
        self.shown_run, self.dialog = 0, ''
        self.load_accounts()
        self.problems = validate(found, self.account_ids())

    def back(self) -> None:
        if self.dirty():
            confirm(
                t("This script's changes are not saved yet."),
                EditMixin.leave,
                title=t('Discard changes?'),
                yes=t('Discard'),
                no=t('Cancel'),
                destructive=True,
            )
            return
        self.leave()

    def leave(self) -> None:
        self.current, self.work, self.selected = '', None, ''
        self.past = self.ahead = ()

    # ------------------------------------------------------------ draft

    def change(self, new: Script) -> None:
        old = self.work
        if old is None or new == old:
            return
        self.past = (*self.past[-UNDO_DEPTH + 1 :], old)
        self.ahead = ()
        self._set(new)

    def _set(self, script: Script) -> None:
        self.work = script
        self.problems = validate(script, self.account_ids())
        if self.selected and all(s.id != self.selected for s in script.steps):
            self.selected = ''

    def undo(self) -> None:
        if not self.past or self.work is None:
            return
        self.ahead = (self.work, *self.ahead[: UNDO_DEPTH - 1])
        self.past, previous = self.past[:-1], self.past[-1]
        self._set(previous)

    def redo(self) -> None:
        if not self.ahead or self.work is None:
            return
        self.past = (*self.past[-UNDO_DEPTH + 1 :], self.work)
        self.ahead, following = self.ahead[1:], self.ahead[0]
        self._set(following)

    def save(self) -> None:
        draft = self.work
        if draft is None:
            return
        store.save(rt().store.db, draft)
        others = tuple(s for s in self.scripts if s.id != draft.id)
        self.scripts = tuple(sorted((*others, draft), key=lambda s: s.name.lower()))
        warn = '; '.join(str(p) for p in self.problems[:3])
        toast(
            t('Script saved'),
            description=warn or None,
            tone='warning' if warn else 'success',
        )
        self.arm()

    def discard(self) -> None:
        stored = self.stored(self.current)
        if stored is None or not self.dirty():
            return
        self.change(stored)
        toast(t('Changes discarded'), description=t('Undo brings them back'))

    # ------------------------------------------------------------ steps

    def select(self, step_id: str) -> None:
        self.selected = '' if self.selected == step_id else step_id

    def add(self, kind: str) -> None:
        draft = self.work
        if draft is None or kind not in KINDS or kind == 'trigger':
            return
        if len(draft.steps) >= MAX_STEPS:
            toast(t('Up to {max} steps', max=MAX_STEPS), tone='warning')
            return
        ids = [s.id for s in draft.steps]
        at = ids.index(self.selected) + 1 if self.selected in ids else len(ids)
        step = new_step(kind)
        self.change(replace(draft, steps=(*draft.steps[:at], step, *draft.steps[at:])))
        self.selected = step.id

    def _edit(self, make: Callable[[int, tuple[Step, ...]], tuple[Step, ...] | None]) -> None:
        draft = self.work
        ids = [] if draft is None else [s.id for s in draft.steps]
        if draft is None or self.selected not in ids:
            return
        steps = make(ids.index(self.selected), draft.steps)
        if steps is not None:
            self.change(replace(draft, steps=steps))

    def move(self, delta: int) -> None:
        def swap(i: int, steps: tuple[Step, ...]) -> tuple[Step, ...] | None:
            j = i + delta
            if i == 0 or not 1 <= j < len(steps):
                return None  # the trigger stays on top
            order = list(steps)
            order[i], order[j] = order[j], order[i]
            return tuple(order)

        self._edit(swap)

    def drop_step(self, raw: object) -> None:
        """A card dragged onto another (`assets/js/flowdrag.js`): `[dragged, target, side]`."""
        draft = self.work
        try:
            dragged, target, side = json.loads(raw if isinstance(raw, str) else '')
        except ValueError, TypeError:
            return
        ids = [] if draft is None else [s.id for s in draft.steps]
        if draft is None or dragged not in ids[1:] or target not in ids or dragged == target:
            return  # the trigger stays on top
        order = [s for s in draft.steps if s.id != dragged]
        at = [s.id for s in order].index(target) + (side != 'before')
        order.insert(max(at, 1), draft.steps[ids.index(dragged)])
        if tuple(order) != draft.steps:
            self.change(replace(draft, steps=tuple(order)))

    def remove(self) -> None:
        self._edit(lambda i, steps: None if i == 0 else (*steps[:i], *steps[i + 1 :]))

    def duplicate(self) -> None:
        def twin(i: int, steps: tuple[Step, ...]) -> tuple[Step, ...] | None:
            if i == 0:
                return None
            copy = replace(steps[i], id=new_step('end').id, label='')
            return (*steps[: i + 1], copy, *steps[i + 1 :])

        self._edit(twin)

    def toggle_enabled(self) -> None:
        self._edit(
            lambda i, s: None if i == 0 else _with(s, i, replace(s[i], enabled=not s[i].enabled))
        )

    def set_param(self, name: str, value: object) -> None:
        text = '1' if value is True else '' if value is False else str(value)
        text = text.strip() if '\n' not in text else text
        self._edit(lambda i, s: None if _is_wav(s[i], name) else _with(s, i, s[i].put(name, text)))

    def set_label(self, value: str) -> None:
        self._edit(lambda i, s: _with(s, i, replace(s[i], label=str(value).strip()[:32])))

    def ask_wav(self, name: str) -> None:
        self.wav_target = name
        open_file(EditMixin.picked_wav, types=WAV_TYPES)

    def picked_wav(self, paths: str | tuple[str, ...]) -> None:
        """The only way to put an audio path in a step: chosen by the user."""
        path = paths if isinstance(paths, str) else paths[0]
        name = self.wav_target
        if name and path.lower().endswith('.wav'):
            self._edit(
                lambda i, s: _with(s, i, s[i].put(name, path)) if _is_wav(s[i], name) else None
            )
        self.wav_target = ''

    # ------------------------------------------------------------ script

    def set_field(self, name: str, value: object) -> None:
        draft = self.work
        if draft is None:
            return
        if name in LIMITS:
            low, high = LIMITS[name]
            try:
                number = int(float(str(value)))
            except ValueError:
                return  # empty field in the middle of typing
            self.change(replace(draft, **{name: max(low, min(high, number))}))
        elif name in {'account', 'active'}:
            self.change(replace(draft, **{name: value}))

    def open_rename(self) -> None:
        if self.work is not None:
            self.rename_name = Field(self.work.name)
            self.rename_description = Field(self.work.description)
            self.dialog = 'rename'

    def apply_rename(self) -> None:
        if self.work is not None:
            name = self.rename_name.value.strip()[:80] or 'Sem nome'
            self.change(replace(self.work, name=name, description=self.rename_description.value))
        self.dialog = ''

    # ------------------------------------------------------------ inputs

    def add_input(self) -> None:
        draft = self.work
        if draft is not None and len(draft.inputs) < MAX_INPUTS:
            self.change(replace(draft, inputs=(*draft.inputs, Ask())))

    def remove_input(self, index: int) -> None:
        draft = self.work
        if draft is not None and 0 <= index < len(draft.inputs):
            self.change(replace(draft, inputs=draft.inputs[:index] + draft.inputs[index + 1 :]))

    def set_input(self, where: tuple[int, str], value: object) -> None:
        draft = self.work
        index, name = where
        if draft is None or not 0 <= index < len(draft.inputs) or name not in ASK_FIELDS:
            return
        ask = draft.inputs[index]
        text = value if isinstance(value, bool) else str(value).strip()
        changed = replace(ask, **{name: text})
        if name == 'label' and (not ask.name or ask.name == var_name(ask.label)):
            changed = replace(changed, name=var_name(str(text)))  # the name follows the question
        inputs = (*draft.inputs[:index], changed, *draft.inputs[index + 1 :])
        self.change(replace(draft, inputs=inputs))


def _with(steps: tuple[Step, ...], index: int, step: Step) -> tuple[Step, ...]:
    return (*steps[:index], step, *steps[index + 1 :])


def _is_wav(step: Step, name: str) -> bool:
    return any(p.name == name and p.kind == 'wav' for p in KINDS[step.kind].params)
