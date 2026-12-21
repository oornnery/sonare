# User guide

## Home

The day's summary (calls, answered, missed, failed, time on the line, average MOS), the pinned scripts, the
recent calls, the accounts (the Keep alive tab shows the state, the latency and the last 30 OPTIONS of each
account, sends an OPTIONS right away and turns on the monitor) and the contacts. Clicking an account selects
it for the next calls.

Three cards handle what needs attention. **Customize** lets you drag each one to another position or column,
hide it and bring it back, like the others.

- **Alerts**: only real problems, each with the button that leads to the fix: the engine stopped
  (Reconnect), accounts with failure or no registration (opens Accounts already filtered), the recordings
  folder without write permission or with less than 1 GiB free (opens Settings › Recording) and Do not
  disturb turned on (Turn off). With no problems, it shows "All good".
- **Quality**: of the answered calls in the last 24 hours or 7 days, the average MOS, the received jitter
  and loss (read from the RTP saved for each call), how many fell below the MOS alert of Settings › General
  (3.5 if it is off) and the best and worst codec by MOS. "—" when there is no measurement; the worst codec
  only appears with two or more codecs.
- **Mode**: Do not disturb and Auto answer of the outgoing account, Record all calls, and Do not disturb on
  all accounts (the same as the bell in the header). The first two stay off on the direct call, which has no
  account.

## Phone

The round button in the corner (Ctrl+D) opens the dialer: choose where to call from ("Direct" or an account),
type the number or URI and press Enter. The Contacts tab calls with one click. Ctrl+R repeats the last call.

An incoming call appears on any screen with **Answer** and **Decline**; the arrow next to Decline chooses the
code: Busy (486) or Unavailable (480). While the call rings, the account's ringtone (Accounts > edit > Features)
repeats until you answer, decline or the caller gives up. It does not ring with Do not disturb, with auto
answer right away or with the account's ringtone set to Silent. With "Key tones" on (the default; turn it off
in Settings > Audio), each key of the dialer plays its DTMF tone right away; with "Early media (183)", the
caller hears their audio before you answer.

## History

On the left, the list with search by number, Call-ID, account, note or tag and the filters All, Missed,
Failed and Scripts (the calls a script dialed, with the "script" badge on the row), account, period and
direction. The period has All (the default), Today, Yesterday, 7 days and 30 days, which count today, and
"Dates…", with start and end. Calls in progress stay at the top. On the right, the chosen call: timer, codec,
MOS, jitter, RTT, loss, PDD and "Ended by", the controls (Mute, Hold, Keypad, Transfer, Hang up and the "…")
and the tabs SIP Ladder, Log, RTP Report and Notes. An ended call has "Call again" and, if there is one, the
recording.

- **PDD** (post-dial delay): the time from the INVITE sent to the first 180 or 183, only on calls made. "—"
  if the call did not ring on the other side or was received.
- **Ended by**: who sent the BYE or the CANCEL ("You" or "Other side") or, on a declined call, which side the
  error code came from, such as "Other side (486)". Both come from the saved SIP trace; "—" when the trace does
  not say.
- **Recording**: below the numbers there is the browser player embedded in the page (`<audio>`): play and
  pause, position bar, time, volume and menu. It only opens files from the recordings folder (the default one
  and the one chosen in Settings › Recording; after changing the folder, reopen Sonare to play the new ones).
  In `--web` mode the server does not serve `Range`: jumping to another point of a very long recording may not
  work.
- **Notes**: a text of up to 4000 characters and up to 20 tags of up to 32 characters, separated by commas.
  **Save** keeps it with the call; the tags appear on the list row and the search finds them, and so do the
  notes.
- **Copy summary** (in the "…"): who, account, direction, start, duration, result, codec, MOS, jitter, loss and
  Call-ID, as plain text. What was not measured does not go in.
- **Clear history** (the trash icon on the list): choose to delete the calls older than 7, 30 or 90 days, or
  all. The signaling, the RTP, the notes and the recording of each one leave the computer. There is no backup
  and no way to undo.

## Contacts and messages

Contacts with several labeled numbers, favorites, preferred account and notes; import of vCard and CSV (Google,
Outlook and Sonare's own). "Monitor" shows the extension's state (BLF) when the server reports it. Inside the
contact: Details (numbers, last call, last message, notes), Messages and Calls. The Message button opens the
conversation; "Open in Messages" goes to the Messages page and "View in History" filters History by the
contact's number. The tabs show how many messages are unread.

The Messages page lists all conversations, with search (name, number or text), an "Unread" filter, the time of
the last message and the unread count, which also appears as a badge on the Messages item of the side bar ("99+"
from 100; a dot on the collapsed bar). Message text is plain: `*`, `#` and backticks appear as they came, with no
Markdown. These are SIP MESSAGE, outside a call: each message shows the time and whether it was delivered, and
those of each day sit under a label (Today, Yesterday, the date). Enter sends and Shift+Enter breaks the line. One
that was not delivered shows the reason and "Try again". In the conversation, "View contact" leads to the contact;
outside the address book, "Save contact" creates one. In a narrow window the list or the conversation appears,
with the arrow to go back.

## Accounts

See [user flows](../user-flows.md). Exporting accounts generates a JSON with no passwords; the general export in
Settings is a different one.

In an account's editor:

- **Codecs**: the same list as Settings > Audio. Drag to change the order; it takes effect right away and for all
  accounts, because simple-phone only accepts codecs for the whole endpoint (changing it reconnects). With none
  chosen, PCMA and PCMU apply.
- **DTMF**: how the digits go out on the call: RFC 4733 (the most accepted), SIP INFO or in-band (tones in the audio
  itself).
- **Ringtone**: the app's own (generated by Sonare), Silent or a WAV file of yours. If the file goes missing, the
  app's ringtone applies.
- **Answer after (s)**, from 0 to 30: with "Auto answer" on, the call rings for that time and is then answered; if
  the caller gives up before, nothing is answered. 0 answers right away.

When importing accounts, an unknown DTMF goes back to RFC 4733 and a WAV that does not exist goes back to the app's
ringtone.

## Scripts

Test flows built from steps (call, wait, DTMF, check quality, repeat...). They run by hand, by interval, by cron,
when a call arrives, when an account registers or after another script, and they only dial authorized
destinations.

### Triggers

| Mode      | When it runs                                                                                                    |
| --------- | --------------------------------------------------------------------------------------------------------------- |
| Register  | Once each time the chosen account (or any one) registers; renewing the registration does not count              |
| After     | After the named script ends (and passed, unless you turn that off), waiting N seconds                           |

In **After**, an empty script field makes the script run after Sonare opens. Whoever is waiting its turn stays in
the queue: only one run goes at a time. A chain of **After** that goes past 5 scripts in a row, for a loop (A after
B, B after A), does not run forever.

### Speak and Listen

Steps from the Audio group, for the open call:

- **Speak** says the text (accepts `${variable}`) with the Piper voice chosen in Settings › Voice.
- **Listen** waits up to 60 s for the other side's next speech, transcribes it with Whisper and stores the text in the
  variable (default `fala`). With **Must contain** (no capitals or accents) the step fails if the phrase does not come,
  or goes to the label of **If it does not contain, go to**. The heard text appears only in the run log, on this
  computer.

Both need the `voz` extra (`uv sync --extra voz`) and a model that **you** downloaded: Sonare never downloads
anything. Without the extra the steps appear in the editor with the warning "Install Sonare with the voz extra" and
the run fails at that step, with the same message.

## Logs and Tools

- **Logs**: All, Errors, SIP, RTP and DTMF; search, account filter, pause, copy and clear. The chosen line shows the
  whole SIP message and the likely cause of the error.
- **Tools**: OPTIONS, URI and SDP and message inspectors, SIP codes, DNS, dial plan.

## Settings

| Section         | What it keeps                                                                                            |
| --------------- | -------------------------------------------------------------------------------------------------------- |
| Variables       | `${name}` for numbers, headers, webhooks and scripts; environments; secrets in the keyring               |
| Audio           | Devices, gains, test tone, echo canceller, codecs, key tones, early media                                |
| Network and NAT | SIP and RTP ports, interface, transport, User-Agent, STUN, public address                                |
| Recording       | When to record, folder, file name, retention (automatic off by default)                                  |
| Voice           | Piper `.onnx` voice file (Speak), Whisper model and speech language (Listen)                             |
| Webhooks        | JSON POST signed with HMAC-SHA256 to the registered URLs                                                 |
| General         | Language, window (start with the system, minimized, close to tray, always on top), keep alive, MOS alert |
| Appearance      | Theme, base color, accent, radius, scale                                                                 |

### Window (Settings › General)

These take effect right away, without Save, and are kept on this computer.

- **Start with the system**: on Linux it writes `~/.config/autostart/sonare.desktop` (or the `XDG_CONFIG_HOME`) and
  turning it off deletes the file; on Windows it uses the user's Run key. On macOS it does not work yet and the switch
  stays off.
- **Check for a new version**: off by default. On, Sonare asks GitHub for the latest version each time it opens; if
  there is a newer one, a notice appears on Home with the Download button, which opens the version's page in the
  browser. Nothing is installed on its own.
- **Start minimized**: on opening, the window is minimized once.
- **Close to tray**: closing the window only hides it and Sonare stays active (calls, registration). It only turns on
  if the tray icon is active; otherwise the switch stays off and says why. "Open Sonare" in the tray, a click on the
  notification and Answer bring the window back; "Quit" in the tray really closes it.
- **Always on top**: the same item of the View menu; now it is kept and reapplied on opening.

Without "Close to tray" on, closing the window quits Sonare.

### Export and import the configuration

**Export...** (in the Settings menu) writes a single `.zip` with everything that is configuration:

| File                | Content                                                                                                              |
| ------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `manifest.toml`     | Format, format version, Sonare version, date                                                                         |
| `config.toml`       | Preferences, appearance, language, fixed phone, Home layout, accounts, variables, webhooks                           |
| `contacts.toml`     | Contacts                                                                                                             |
| `scripts/<id>.json` | One script per file, the same JSON as Scripts > Export                                                               |

The files are TOML and you can open and edit them by hand. **No password goes in the file**: those of the accounts and
the values of secret-type variables stay in this machine's keyring, and the export's notice says how many stayed out.
On the other machine, type the passwords again. The recording folder does not go either (it is a path on this machine).
History, messages, recordings and the authorized destinations of the scripts are not part of the configuration.

**Import...** reads the `.zip`, validates everything and shows the summary before writing. You confirm:

- **Merges, does not replace**: what has the same id (account, webhook, script, variable) or the same number (contact)
  is updated; what is new comes in; nothing is deleted.
- What is new comes in **off** (account, webhook, script). An account, webhook or script that already existed and changed
  its server, URL or steps also turns off: turn on again the ones you recognize. The on switches and the automatic answer
  of those that already existed stay as they are here.
- An imported contact does not subscribe to presence or BLF.
- Before writing, Sonare keeps a copy of the current configuration in `backups/` (in the data folder), in the same
  format, and rehearses the write on a copy of the database. A corrupted file, one too large, with a suspicious path, of a
  newer format or with an invalid preference is refused without changing anything. An invalid item (an account with a wrong
  field, for example) is left out and appears listed in the summary.
- The `.zip` of JSON from versions 0.0.x is still accepted.

The imported language takes effect at the next opening.

## Shortcuts

Ctrl+/ (or Help > Shortcuts) shows this list. The call keys act on the active call: the answered one, otherwise the one
ringing, otherwise the most recent. With no call, they do nothing.

| Shortcut                 | Action                                              |
| ------------------------ | --------------------------------------------------- |
| Ctrl+K                   | Search or call (the command palette)                |
| Ctrl+B                   | Collapse the side bar                               |
| Ctrl+/                   | Show the shortcuts                                  |
| Ctrl+F                   | Search the page (goes to its search field)          |
| Ctrl+N                   | New contact                                         |
| Ctrl+= · Ctrl+- · Ctrl+0 | Zoom in, zoom out and reset the zoom to normal      |
| F11                      | Full screen (app window only)                       |
| Esc                      | Close the window or the search                      |
| Ctrl+Q                   | Quit                                                |
| Ctrl+D                   | Open the phone                                      |
| Ctrl+R, Ctrl+Shift+R     | Repeat the last call                                |
| Ctrl+1…9                 | Choose the outgoing account                         |
| Enter                    | Call the typed number                               |
| Ctrl+Enter               | Answer the ringing call                             |
| Ctrl+E                   | Hang up                                             |
| Ctrl+M                   | Mute                                                |
| Ctrl+H                   | Hold                                                |
| Ctrl+T                   | Transfer (asks for the destination)                 |

The zoom moves through the scales of the Appearance panel (90%, 100%, 110% and 125%) and is saved.

## Command palette

Ctrl+K (or the search button in the header) opens the palette; type to filter and Enter runs it.

- **Go to**: each page and each Settings section (Settings › Audio, Network and NAT, Recording...).
- **Phone**: Call a number..., Open the phone and Redial. While there is a call, also Answer (if ringing), Hang up,
  Mute, Hold, Keypad and Transfer.
- **Actions**: New account, New contact, New script, import and export, Reconnect accounts, Shortcuts, About Sonare
  and Quit.

Ardor does not pass the text typed in the palette to the application, so it does not offer "Call" with what you typed.
Type "call" and choose **Call a number...**: a dialog asks for the number, extension or SIP URI and Enter calls through
the outgoing account, like the dialer.

## Menus

- **File**: New account, New contact, New script, Import contacts, import and export accounts or everything,
  **Reconnect accounts** (restarts the engine with the same preferences; the accounts reopen and register again; with a
  call in progress, it asks first because the calls drop), Settings and Quit.
- **View**: the pages, side bar, theme, Zoom in, Zoom out, Normal zoom, Full screen and Always on top (app window only;
  it is saved).
- **Call**: Open the phone, Repeat the last, See the calls, Answer, Hang up, Mute, Hold, Keypad (opens the dialer on the
  keys) and Transfer, which are off with no call, and the Do not disturb, Auto answer and Record modes (the first two
  apply to the outgoing account).
- **Help**: Shortcuts and **About Sonare**, with the versions of Sonare and simple-phone, the one of Python, the system
  and the data folder.
