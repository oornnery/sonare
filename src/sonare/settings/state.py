"""Settings: app preferences, variables, webhooks and appearance. Lives in `Sonare.prefs`."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from ardor import Field, Look, confirm, copy, pick_folder, quit_app, set_theme, toast

from sonare import i18n
from sonare.fmt import plain
from sonare.folder import open_folder
from sonare.i18n import t
from sonare.runtime import rt
from sonare.settings import prefs as prefs_mod
from sonare.settings import variables as vars_mod
from sonare.settings import webhooks as hooks_mod
from sonare.settings.prefs import Prefs
from sonare.settings.voice import VoiceForm
from sonare.telephony.models import (
    AccountFailed,
    CallChanged,
    CallEnded,
    Event,
    MessageReceived,
    NatDetected,
    WebhookSent,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

ENGINE_FIELDS = (
    'sip_port', 'rtp_port', 'bind_address', 'user_agent', 'transport', 'stun', 'public_address',
    'codecs', 'media', 'ec_tail', 'rx_drop_pct', 'tx_drop_pct', 'capture_rtp',
)  # fmt: skip


class SettingsState(VoiceForm):
    section: str = 'variables'
    saved: Prefs = Prefs()
    # the preferences form: becomes `Prefs` on save
    sip_port: Field = Field('5070')
    rtp_port: Field = Field('40000')
    bind_address: Field = Field()
    user_agent: Field = Field()
    transport: str = 'udp'
    stun: Field = Field()
    public_address: Field = Field()
    codecs: tuple[str, ...] = ()
    media: str = 'mic'
    ec_tail: int = 200
    rx_drop_pct: int = 0
    tx_drop_pct: int = 0
    capture_rtp: bool = False
    hide_digits: bool = False
    key_tones: bool = True
    early_media: bool = False
    send_typing: bool = True
    record_scope: str = 'all'
    record_name: Field = Field('{date}-{time}_{number}')
    record_folder: str = ''
    default_folder_path: str = ''  # the default recordings folder, before any choice
    record_keep_days: Field = Field('0')
    monitor_interval_text: Field = Field('30')
    mos_alert: Field = Field('3.5')
    error: str = ''
    config_opened: bool = False  # config.toml was written and opened: Reload shows
    config_draft: str | None = None  # the config.toml being edited; None: as in the settings
    config_base: str = ''  # the settings, as text, when the edit started
    # the export and import dialogs
    pack: str = ''  # 'export' or 'import': the open one
    pack_secrets: bool = False  # the export takes the passwords along
    pack_pass: Field = Field()
    pack_again: Field = Field()
    pack_error: str = ''
    pack_path: str = ''  # the .zip being imported
    pack_text: str = ''  # what it changes here
    nat: str = ''
    look: Look = Look()
    language: str = i18n.DEFAULT  # the chosen one; it applies the next time Sonare opens
    # variables
    variables: tuple[vars_mod.Variable, ...] = ()
    secrets_set: tuple[
        str, ...
    ] = ()  # secrets with a value in the vault, in the environment in use
    envs: tuple[str, ...] = (vars_mod.DEFAULT_ENV,)
    env: str = vars_mod.DEFAULT_ENV
    var_filter: str = 'all'
    var_search: Field = Field()
    var_open: bool = False
    var_editing: str = ''  # name of the variable being edited; empty: new
    var_name: Field = Field()
    var_kind: str = 'text'
    var_value: Field = Field()
    var_error: str = ''
    env_open: bool = False
    env_name: Field = Field()
    # webhooks
    hooks: tuple[hooks_mod.Webhook, ...] = ()
    hook_status: tuple[tuple[str, str], ...] = ()  # (id, text of the last send)
    hook_open: bool = False
    hook_id: str = ''
    hook_url: Field = Field()
    hook_secret: Field = Field()
    hook_events: tuple[str, ...] = ('call.ended',)
    hook_error: str = ''
    live: tuple[str, ...] = ()  # calls already notified (call.incoming)
    answered: tuple[str, ...] = ()  # calls already notified (call.answered)

    # ------------------------------------------------------------ lifecycle

    def boot(self) -> None:
        store = rt().store
        self._fill(prefs_mod.load(store))
        self.look, self.language = look_of(store), i18n.chosen()
        set_theme(self.look.mode)
        self.variables, self.envs = vars_mod.load(store), vars_mod.environments(store)
        self.env = store.get('var_env', vars_mod.DEFAULT_ENV)
        self.hooks = hooks_mod.load(store)
        self.default_folder_path = str(rt().recordings)
        if self.record_folder:
            rt().recordings = Path(self.record_folder)
        self._publish_variables()
        self._prune_recordings()

    @property
    def monitor_interval(self) -> int:
        return self.saved.monitor_interval

    def preview_values(self) -> dict[str, str]:
        """The values of the environment in use for on-screen previews; a secret appears masked."""
        return {v.name: '•••' if v.kind == 'secret' else v.value(self.env) for v in self.variables}

    def on_event(self, event: Event) -> None:
        match event:
            case NatDetected():
                self.nat = event.nat or event.error
            case WebhookSent():
                self._hook_sent(event)
            case _ if self.hooks:
                self._hook_event(event)
            case _:
                pass

    def go(self, section: str) -> None:
        self.section = section

    # ------------------------------------------------------------ preferences

    def _fill(self, p: Prefs) -> None:
        self.saved = p
        self.sip_port, self.rtp_port = Field(str(p.sip_port)), Field(str(p.rtp_port))
        self.bind_address, self.user_agent = Field(p.bind_address), Field(p.user_agent)
        self.transport, self.codecs, self.media, self.ec_tail = (
            p.transport,
            p.codecs,
            p.media,
            p.ec_tail,
        )
        self.rx_drop_pct, self.tx_drop_pct = p.rx_drop_pct, p.tx_drop_pct
        self.key_tones, self.early_media = p.key_tones, p.early_media
        self.send_typing, self.capture_rtp = p.send_typing, p.capture_rtp
        self.hide_digits = p.hide_digits
        self.stun, self.public_address = Field('\n'.join(p.stun)), Field(p.public_address)
        self.record_scope, self.record_folder = p.record_scope, p.record_folder
        self.record_name, self.record_keep_days = (
            Field(p.record_name),
            Field(str(p.record_keep_days)),
        )
        self.monitor_interval_text = Field(str(p.monitor_interval))
        self.mos_alert = Field(plain(p.mos_alert))
        self.fill_voice(p)
        self.error = ''

    def draft_prefs(self) -> Prefs:
        """The preferences as in the form. Raises `ValueError` with the message."""

        def number(field: Field, name: str, cast=int):
            try:
                return cast(field.value.strip().replace(',', '.'))
            except ValueError:
                raise ValueError(t('{name}: use a number', name=name)) from None

        return Prefs(
            sip_port=number(self.sip_port, t('Local SIP port')),
            rtp_port=number(self.rtp_port, t('Initial RTP port')),
            bind_address=self.bind_address.value.strip(),
            user_agent=self.user_agent.value.strip(),
            transport=self.transport,
            stun=tuple(x.strip() for x in self.stun.value.splitlines() if x.strip()),
            public_address=self.public_address.value.strip(),
            codecs=self.codecs,
            media=self.media,
            ec_tail=self.ec_tail,
            rx_drop_pct=self.rx_drop_pct,
            tx_drop_pct=self.tx_drop_pct,
            capture_rtp=self.capture_rtp,
            hide_digits=self.hide_digits,
            key_tones=self.key_tones,
            early_media=self.early_media,
            send_typing=self.send_typing,
            record_scope=self.record_scope,
            record_name=self.record_name.value.strip(),
            record_folder=self.record_folder,
            record_keep_days=number(self.record_keep_days, t('Keep for (days)')),
            monitor_interval=number(self.monitor_interval_text, t('OPTIONS monitor every (s)')),
            mos_alert=number(self.mos_alert, t('Alert when MOS is below'), float),
            tts_voice=self.tts_voice,
            stt_model=self.stt_model.value.strip(),
            stt_language=self.stt_language,
        )

    def dirty(self) -> bool:
        try:
            return self.draft_prefs() != self.saved
        except ValueError:
            return True

    def save(self) -> None:
        try:
            new = self.draft_prefs()
            self.check_voice()
        except ValueError as exc:
            self.error = str(exc)
            return
        self._commit(new)

    def close_pack(self) -> None:
        self.pack = self.pack_error = self.pack_path = self.pack_text = ''
        self.pack_pass, self.pack_again, self.pack_secrets = Field(), Field(), False

    def reload(self) -> None:
        """After importing: everything Settings shows comes from the database again."""
        store = rt().store
        self.variables, self.envs = vars_mod.load(store), vars_mod.environments(store)
        self.hooks, self.look = hooks_mod.load(store), look_of(store)
        set_theme(self.look.mode)
        self._publish_variables()
        self._commit(prefs_mod.load(store), quiet=True)

    def set_codecs(self, order: tuple[str, ...]) -> None:
        """The codec list applies immediately, from Settings or the account editor, without
        touching the rest
        of the form that has not been saved yet."""
        self.codecs = tuple(dict.fromkeys(order))
        self._commit(replace(self.saved, codecs=self.codecs), keep_draft=True)

    def _commit(self, new: Prefs, *, quiet: bool = False, keep_draft: bool = False) -> None:
        old, store = self.saved, rt().store
        prefs_mod.save(store, new)
        if keep_draft:
            self.saved = new
        else:
            self._fill(new)
        rt().recordings = Path(new.record_folder or self.default_folder_path)
        changed = {f for f in ENGINE_FIELDS if getattr(old, f) != getattr(new, f)}
        if changed == {'codecs'}:
            rt().engine.set_codecs(new.codecs)  # without restarting: applies from the next call
        elif changed:
            self.restart_engine()
            if not quiet:
                toast(t('Saved · reconnecting'), tone='success')
        elif not quiet:
            toast(t('Saved'), tone='success')

    def restart_engine(self) -> None:
        """Restarts the engine with the saved preferences: the accounts reopen and register."""
        services = rt()
        accounts = [(a, services.vault.get(a.id)) for a in services.store.accounts() if a.enabled]
        services.engine.reconfigure(self.saved.engine(), accounts)

    def discard(self) -> None:
        self._fill(self.saved)

    def set_ec_tail(self, value: float) -> None:
        self.ec_tail = int(value)

    def set_rx_drop(self, value: float) -> None:
        self.rx_drop_pct = int(value)

    def set_tx_drop(self, value: float) -> None:
        self.tx_drop_pct = int(value)

    def choose_folder(self) -> None:
        pick_folder(SettingsState.folder_picked)

    def folder_picked(self, path: str | tuple[str, ...]) -> None:
        self.record_folder = path[0] if isinstance(path, tuple) else path

    def default_folder(self) -> None:
        self.record_folder = ''

    def open_folder(self) -> None:
        open_folder(Path(self.record_folder or self.default_folder_path))

    def detect_nat(self) -> None:
        self.nat = t('testing…')
        rt().engine.detect_nat()

    def choose_language(self, code: str) -> None:
        i18n.choose(code)
        self.language = code
        confirm(
            t('The language changes when Sonare opens again. Closing now hangs up calls.'),
            SettingsState.close_app,
            on_no=SettingsState.language_later,
            title=t('Close Sonare now?'),
            yes=t('Close'),
            no=t('Later'),
        )

    def language_later(self) -> None:
        toast(t('The language changes the next time Sonare opens.'), tone='success')

    def close_app(self) -> None:
        quit_app()

    def prune_now(self) -> None:
        removed = self._prune_recordings()
        if removed:
            toast(t('{n} recordings deleted', n=removed))
        else:
            toast(t('No recording is past its limit'))

    def _prune_recordings(self) -> int:
        removed = 0
        for path in prefs_mod.old_recordings(rt().recordings, self.saved.record_keep_days):
            try:
                path.unlink()
                removed += 1
            except OSError as exc:
                rt().journal.log('warning', 'recording', f'{path.name}: {exc}')
        return removed

    # ------------------------------------------------------------ appearance

    def restyle(self, look: Look) -> None:
        self.look = look
        store = rt().store
        store.set('look', json.dumps(asdict(look)))
        store.set('theme', look.mode)
        set_theme(look.mode)

    # ------------------------------------------------------------ variables

    def _publish_variables(self) -> None:
        vault = rt().vault
        rt().engine.set_variables(vars_mod.resolve(rt().store, vault))
        self.secrets_set = tuple(
            v.name
            for v in self.variables
            if v.kind == 'secret'
            and any(
                vault.get(vars_mod.secret_key(env, v.name)) is not None
                for env in (self.env, vars_mod.DEFAULT_ENV)
            )
        )

    def new_variable(self) -> None:
        self.var_open, self.var_editing, self.var_error = True, '', ''
        self.var_name, self.var_kind, self.var_value = Field(), 'text', Field()

    def edit_variable(self, name: str) -> None:
        variable = next(v for v in self.variables if v.name == name)
        shown = '' if variable.kind == 'secret' else dict(variable.values).get(self.env, '')
        self.var_open, self.var_editing, self.var_error = True, name, ''
        self.var_name, self.var_kind, self.var_value = Field(name), variable.kind, Field(shown)

    def close_variable(self) -> None:
        self.var_open = False

    def save_variable(self) -> None:
        name = self.var_name.value.strip()
        try:
            variable = self._variable(name)
        except ValueError as exc:
            self.var_error = str(exc)
            return
        store, vault = rt().store, rt().vault
        if self.var_editing and name != self.var_editing:
            old = next(v for v in self.variables if v.name == self.var_editing)
            vars_mod.rename(store, vault, old, name, self.envs)
        vars_mod.save(store, variable)
        value = self.var_value.value
        if variable.kind == 'secret' and value:  # empty keeps the value stored in the vault
            vault.set(vars_mod.secret_key(self.env, name), value, remember=True)
        self.variables = vars_mod.load(store)
        self.var_open = False
        self._publish_variables()
        if variable.kind == 'secret' and value:
            self._reopen_with_password(name)

    @staticmethod
    def _reopen_with_password(name: str) -> None:
        """The accounts whose password is `${name}` register again with the new value."""
        services, reference = rt(), f'${{{name}}}'
        for account in services.store.accounts():
            stored = services.vault.get(account.id)
            if account.enabled and stored == reference:
                services.engine.open_account(account, stored)

    def _variable(self, name: str) -> vars_mod.Variable:
        if not vars_mod.NAME.fullmatch(name):
            raise ValueError(t('Invalid name: use letters, numbers and _'))
        if name != self.var_editing and any(v.name == name for v in self.variables):
            raise ValueError(t('${{{name}}} already exists', name=name))
        kind, value = self.var_kind, self.var_value.value.strip()
        if kind not in vars_mod.KINDS:
            raise ValueError(t('Unknown type'))
        if kind == 'number' and value and not is_number(value):
            raise ValueError(t('The value must be a number'))
        old = next((v for v in self.variables if v.name == (self.var_editing or name)), None)
        if kind == 'secret':
            return vars_mod.Variable(name, kind)
        return replace(old or vars_mod.Variable(name), name=name, kind=kind).with_value(
            self.env, value
        )

    def set_value(self, name: str, text: str) -> None:
        """A value typed in the table: stored right away, for the environment in use."""
        variable = next((v for v in self.variables if v.name == name), None)
        if variable is None or variable.kind == 'secret':
            return
        if variable.kind == 'number' and text.strip() and not is_number(text):
            toast(t('The value must be a number'), tone='warning')
            return
        vars_mod.save(rt().store, variable.with_value(self.env, text))
        self.variables = vars_mod.load(rt().store)
        self._publish_variables()

    def copy_reference(self, name: str) -> None:
        copy(f'${{{name}}}')
        toast(t('Copied'))

    def ask_delete_variable(self, name: str) -> None:
        confirm(
            t('Delete ${{{name}}}? What uses it stops working.', name=name),
            SettingsState.delete_variable,
            value=name,
            title=t('Delete variable?'),
            yes=t('Delete'),
            no=t('Cancel'),
            destructive=True,
        )

    def delete_variable(self, name: str) -> None:
        variable = next(v for v in self.variables if v.name == name)
        vars_mod.delete(rt().store, rt().vault, variable, self.envs)
        self.variables = vars_mod.load(rt().store)
        self._publish_variables()

    def choose_env(self, env: str) -> None:
        self.env = env
        rt().store.set('var_env', env)
        self._publish_variables()

    def new_env(self) -> None:
        self.env_open, self.env_name, self.var_error = True, Field(), ''

    def close_env(self) -> None:
        self.env_open = False

    def save_env(self) -> None:
        name = self.env_name.value.strip()
        if not vars_mod.ENV_NAME.fullmatch(name):
            self.var_error = t('Use letters, numbers, _ . and -')
            return
        if name in self.envs:
            self.var_error = t('This environment already exists')
            return
        self.envs = (*self.envs, name)
        rt().store.set('var_envs', json.dumps(list(self.envs[1:])))
        self.env_open = False
        self.choose_env(name)

    # ------------------------------------------------------------ webhooks

    def new_hook(self) -> None:
        self.hook_open, self.hook_id, self.hook_error = True, '', ''
        self.hook_url, self.hook_secret, self.hook_events = Field(), Field(), ('call.ended',)

    def edit_hook(self, hook_id: str) -> None:
        hook = next(h for h in self.hooks if h.id == hook_id)
        self.hook_open, self.hook_id, self.hook_error = True, hook_id, ''
        self.hook_url, self.hook_secret = Field(hook.url), Field(hook.secret)
        self.hook_events = hook.events

    def close_hook(self) -> None:
        self.hook_open = False

    def toggle_hook_event(self, event: str, on: bool) -> None:
        chosen = [
            e
            for e in hooks_mod.EVENTS
            if (e == event and on) or (e != event and e in self.hook_events)
        ]
        self.hook_events = tuple(chosen)

    def save_hook(self) -> None:
        try:
            url, secret = (
                hooks_mod.check_url(self.hook_url.value),
                hooks_mod.check_secret(self.hook_secret.value),
            )
        except ValueError as exc:
            self.hook_error = str(exc)
            return
        old = next((h for h in self.hooks if h.id == self.hook_id), None)
        hook = hooks_mod.Webhook(
            self.hook_id or uuid4().hex[:8],
            url,
            self.hook_events,
            old.enabled if old else True,
            secret,
        )
        self._store_hooks(
            tuple(hook if h.id == hook.id else h for h in self.hooks)
            if old
            else (*self.hooks, hook)
        )
        self.hook_open = False

    def toggle_hook(self, hook_id: str) -> None:
        self._store_hooks(
            tuple(replace(h, enabled=not h.enabled) if h.id == hook_id else h for h in self.hooks)
        )

    def duplicate_hook(self, hook_id: str) -> None:
        source = next(h for h in self.hooks if h.id == hook_id)
        self._store_hooks((*self.hooks, replace(source, id=uuid4().hex[:8], enabled=False)))

    def delete_hook(self, hook_id: str) -> None:
        self._store_hooks(tuple(h for h in self.hooks if h.id != hook_id))

    def test_hook(self, hook_id: str) -> None:
        hook = next(h for h in self.hooks if h.id == hook_id)
        self._status(hook_id, t('sending…'))
        self._send(hook, 'test', {'text': 'Evento de teste do Sonare'})

    def _store_hooks(self, hooks: tuple[hooks_mod.Webhook, ...]) -> None:
        hooks_mod.save_all(rt().store, hooks)
        self.hooks = hooks

    def _status(self, hook_id: str, text: str) -> None:
        self.hook_status = (*((i, s) for i, s in self.hook_status if i != hook_id), (hook_id, text))

    def fire(self, event: str, data: Mapping[str, object]) -> None:
        """Notifies the active webhooks that checked `event`. Other areas may call it (scripts)."""
        for hook in self.hooks:
            if hook.enabled and event in hook.events:
                self._send(hook, event, data)

    def _send(self, hook: hooks_mod.Webhook, event: str, data: Mapping[str, object]) -> None:
        events = rt().engine.events

        def report(ok: bool, detail: str) -> None:
            events.put(WebhookSent(hook.id, event, ok, detail))

        hooks_mod.post(hook, event, data, dict(rt().engine.variables), report)

    def _hook_sent(self, event: WebhookSent) -> None:
        if event.ok:
            self._status(event.hook_id, t('ok'))
        else:
            self._status(event.hook_id, t('failed: {detail}', detail=event.detail))
        if not event.ok:
            url = next((h.url for h in self.hooks if h.id == event.hook_id), '?')
            rt().journal.log('error', 'webhook', f'{event.event} → {url}: {event.detail}')

    def _hook_event(self, event: Event) -> None:
        match event:
            case CallChanged(call=call):
                if call.incoming and call.ref not in self.live:
                    self.live = (*self.live, call.ref)
                    self.fire(
                        'call.incoming',
                        {
                            'account': call.account_id,
                            'remote': call.remote,
                            'call_id': call.call_id,
                        },
                    )
                if call.answered_at is not None and call.ref not in self.answered:
                    self.answered = (*self.answered, call.ref)
                    self.fire(
                        'call.answered',
                        {
                            'account': call.account_id,
                            'remote': call.remote,
                            'call_id': call.call_id,
                        },
                    )
            case CallEnded(record=r):
                self.live = tuple(x for x in self.live if x != r.ref)
                self.answered = tuple(x for x in self.answered if x != r.ref)
                data = {
                    'account': r.account_id, 'direction': 'in' if r.incoming else 'out',
                    'remote': r.remote, 'code': r.code, 'reason': r.reason, 'call_id': r.call_id,
                    'mos': r.mos, 'connected': r.duration,
                }  # fmt: skip
                self.fire('call.ended', data)
                if r.mos is not None and r.mos < self.saved.mos_alert:
                    self.fire('call.low_mos', data)
            case AccountFailed():
                self.fire('account.failed', {'account': event.account_id, 'reason': event.error})
            case MessageReceived():
                self.fire(
                    'message.received',
                    {'account': event.account_id, 'from': event.sender, 'body': event.body},
                )
            case _:
                pass


def is_number(text: str) -> bool:
    try:
        float(text.strip().replace(',', '.'))
    except ValueError:
        return False
    return True


def look_of(store) -> Look:
    """The stored appearance (or just the theme, from before the full appearance)."""
    try:
        data = json.loads(store.get('look', '{}'))
        return (
            replace(Look(), **{k: v for k, v in data.items() if k in Look.__dataclass_fields__})
            if data
            else Look(mode=store.get('theme', 'system'))
        )
    except ValueError, TypeError:
        return Look()
