"""The script state fields. The parts (`editing`, `running`, `state`) inherit from here."""

from __future__ import annotations

from ardor import Field, State

from sonare.automation.model import Problem, Script  # noqa: TC001 - the State reads the types
from sonare.automation.store import RunRecord  # noqa: TC001
from sonare.i18n import t
from sonare.runtime import rt
from sonare.telephony.models import DIRECT

Answers = tuple[tuple[str, str], ...]


class ScriptsData(State):
    # list
    query: Field = Field()
    filter: str = 'all'  # all, pinned, auto
    scripts: tuple[Script, ...] = ()
    # editor: `work` is the open script with the changes not yet saved
    current: str = ''
    work: Script | None = None
    selected: str = ''
    search: Field = Field()  # the palette search
    past: tuple[Script, ...] = ()
    ahead: tuple[Script, ...] = ()
    zoom: float = 1.0  # the flow size (screen only; not saved in the script)
    problems: tuple[Problem, ...] = ()
    wav_target: str = ''  # the field waiting for the chosen file
    # dialogs: new, rename, inputs, ask, destinations, summary
    dialog: str = ''
    rename_name: Field = Field()
    rename_description: Field = Field()
    ask_id: str = ''
    answers: Answers = ()
    ask_error: str = ''
    remembered: tuple[tuple[str, Answers], ...] = ()  # the latest answers of each script
    # run
    accounts: tuple[tuple[str, str], ...] = ()
    destinations: tuple[str, ...] = ()
    pattern: Field = Field()
    last: RunRecord | None = None  # the run in progress or the last one of this session
    runs: tuple[RunRecord, ...] = ()
    shown_run: int = 0  # 0: the session one (`last`)
    panel_open: bool = False
    run_tab: str = 'steps'  # steps, calls, summary, compare
    other_run: int = 0  # the run chosen to compare with
    metric: str = 'mos_avg'
    export_run: int = 0  # the run waiting for the CSV file

    def arm(self) -> None:
        """Re-evaluates the automatic triggers (done in `running`)."""

    def find(self, script_id: str) -> Script | None:
        if self.work is not None and self.work.id == script_id:
            return self.work
        return next((s for s in self.scripts if s.id == script_id), None)

    def stored(self, script_id: str) -> Script | None:
        return next((s for s in self.scripts if s.id == script_id), None)

    def dirty(self) -> bool:
        return self.work is not None and self.work != self.stored(self.work.id)

    def account_ids(self) -> set[str]:
        return {account_id for account_id, _ in self.accounts}

    def load_accounts(self) -> None:
        enabled = ((a.id, a.label) for a in rt().store.accounts() if a.enabled)
        self.accounts = ((DIRECT, t('Direct (IP or URI)')), *enabled)

    def last_run(self, script_id: str) -> RunRecord | None:
        if self.last is not None and self.last.scenario_id == script_id:
            return self.last
        return next((r for r in self.runs if r.scenario_id == script_id), None)
