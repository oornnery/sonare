# User guide

## Home

The day's summary: calls, answered, missed, failed, time on the line, average MOS. Also the pinned scripts,
recent calls, accounts and contacts. Clicking an account selects it for the next calls.

The statistics are cards too: success and quality, final SIP codes and MOS by day, with one period switch at the top. **Customize** drags any card and **Add** brings in the ones left out (MOS by account, MOS by destination). The app name in the sidebar opens a menu with the everyday commands.

## Profiles

A profile is a separate set of accounts, contacts, settings, history and recordings: one for work,
one for a test lab. **Profile** in the app-name menu lists them; **New profile** creates one.
Changing profile closes Sonare and opens it again on the other, so hang up first. The language is
the same for all of them. The default profile is the data folder itself; the others are in
`profiles/<name>` inside it. There is no delete in the app: remove the folder.

- **Keep alive** tab: each account's state, latency and last 30 OPTIONS. It sends an OPTIONS right away and
  turns on the monitor.

**Customize** drags each card to another position or column, and hides or shows it. Three cards show what
needs attention:

- **Alerts**: real problems only, each with the button that fixes it: engine stopped (Reconnect); accounts with
  a failure or no registration (opens Accounts, filtered); recordings folder not writable or under 1 GiB free
  (opens Settings › Recording); Do not disturb on (Turn off). With no problems it shows "All good".
- **Quality**: for answered calls in the last 24 hours or 7 days, the average MOS, received jitter and loss (from
  each call's saved RTP), how many fell below the MOS alert in Settings › General (3.5 if off), and the best and
  worst codec by MOS. "—" when there is no measurement. The worst codec appears only with two or more codecs.
- **Mode**: Do not disturb and Auto answer (of the outgoing account), Record all calls, and Do not disturb on all
  accounts (the same as the bell in the header). The first two are off on the direct call, which has no account.

## Narrow window

Below 768 px wide the menu is at the bottom: **Home**, **History**, **Phone**, **Contacts** and **More**. More has the
profile, Messages, Accounts, Scripts, Logs, Tools and Settings. Phone opens the dialer over the whole page; tap it
again to close. The Sonare icon at the top opens the app menu.

## Phone

The round button in the corner (Ctrl+D) opens the dialer. Choose where to call from ("Direct" or an account),
type the number or URI, and press Enter. The Contacts tab calls with one click. Ctrl+R repeats the last call.
During a call the dialer shows who it is with; click there to open the call.

An incoming call appears on any screen with **Answer** and **Decline**. The arrow next to Decline picks the code:
Busy (486) or Unavailable (480). The account's ringtone (Accounts > edit > Features) repeats while the call rings,
until you answer, decline, or the caller gives up. It does not ring with Do not disturb, with auto answer right
away, or with the ringtone set to Silent.

"Key tones" is on by default (turn it off in Settings > Audio). Each dialer key then plays its DTMF tone right away.
"Early media (183)" lets the caller be heard before you answer.

## History

On the left, the list. Search by number, Call-ID, account, note or tag. Tabs: All, Missed, Failures and Scripts (calls
a script dialed, with a "script" badge on the row). **Filters** holds account, period and direction, and says how many
are on. Period: All (the default), Today, Yesterday, 7 days, 30 days (these count today), or "Dates…" for a start and
end. Calls in progress stay at the top. The download icon saves the calls in the list as a CSV.

On the right, the chosen call: timer, codec, MOS, jitter, RTT, loss, PDD and "Ended by". During the call, two bars show
how loud the microphone and the other side are, and **Volume** changes both. Controls: Mute, Hold, Keypad, Transfer,
Play audio, Hang up and "…". Tabs: SIP Ladder, Log, SDP, RTP Report, Notes and Text. An ended call has "Call again" and its
recording, if there is one. Its "…" exports the ladder, the SIP messages, a `.pcap` and the report, all without
credentials. The `.pcap` opens in Wireshark and holds only the SIP messages Sonare saw, not the audio.
For a file with the audio too, turn on "Keep the audio packets of each call" in Settings > Recording before the call.
Then the "…" of the last 5 ended calls has **Export as PCAP (with audio)**. Whoever opens that file can hear the call,
even one that used SRTP. The packets stay in memory until Sonare quits.
The ladder also marks each DTMF digit of a call of this session, with its method and duration. The report and the
`.zip` list the digits too, so a PIN typed during the call goes with them. To replace each digit with "x" in both, turn
on "Hide the digits typed in the call" in Settings > Recording.

- **Play audio**: choose a WAV and the other side hears it. **Stop audio** ends it.
- **Text**: real-time text (RTT) of the call. Turn on **Real-time text (RTT)** in the account; the other side needs
  it too. What they type shows letter by letter. Yours leaves when you press Enter. The text is kept only until
  Sonare closes.
- **PDD** (post-dial delay): time from the INVITE sent to the first 180 or 183. Only on calls made. "—" if the call
  did not ring on the other side, or was received.
- **Ended by**: who sent the BYE or CANCEL ("You" or "Other side"). On a declined call, the side the error code came
  from, such as "Other side (486)". Both come from the saved SIP trace. "—" when the trace does not say.
- **Recording**: a player under the numbers, with one track for You and one for the Other side. Click a track to jump to
  that point, and the speaker icon to mute that side. Recordings from before 0.0.27 have a single track. It opens only
  files in the recordings folder (the default one, or the one in Settings › Recording). After a folder change, reopen
  Sonare to play the new ones. In `--web` mode the server does not serve `Range`, so jumping to a point in a very long
  recording may fail.
- **Notes**: up to 4000 characters and up to 20 tags of up to 32 characters, separated by commas. **Save** keeps
  them. Tags show on the list row. Search finds tags and notes.
- **Copy summary** (in "…"): who, account, direction, start, duration, result, codec, MOS, jitter, loss and Call-ID,
  as plain text. Unmeasured values are left out.
- **Clear history** (the trash icon on the list): delete the calls older than 7, 30 or 90 days, or all of them. The
  signaling, RTP, notes and recording of each call leave the computer. There is no backup and no undo.

## Contacts and messages

Contacts have several labeled numbers, favorites, a preferred account and notes. Import vCard and CSV (Google,
Outlook and Sonare's own). "Monitor" shows the extension's state (BLF) when the server reports it. A contact has
Details (numbers, last call, last message, notes), Messages and Calls. The Message button opens the conversation.
"Open in Messages" goes to the Messages page. "View in History" filters History by the contact's number. The tabs
show how many messages are unread.

The Messages page lists all conversations. Search by name, number or text, or use the "Unread" filter. Each row shows
the time of the last message and the unread count. The unread count also appears as a badge on the Messages item of
the side bar ("99+" from 100; a dot on the collapsed bar).

Message text is plain: `*`, `#` and backticks show as typed, with no Markdown. These are SIP MESSAGEs, sent outside a
call. Each message shows its time and whether it was delivered. Messages are grouped by day under a label (Today,
Yesterday, the date). Enter sends, and Shift+Enter breaks the line. An undelivered message shows the reason and "Try
again". In a conversation, "View contact" opens the contact. For a number outside the address book, "Save contact"
creates one. In a narrow window, the list or the conversation shows, with an arrow to go back.

"typing…" shows while the other side writes, if their phone reports it. Sonare tells them when you write; turn that off
in Settings › General.

## Accounts

See [user flows](../user-flows.md). Exporting accounts writes JSON with no passwords. The general export in Settings is
a different file.

A new account needs only the server, the user and the password. Everything else is under **Advanced**, which says how
many options differ from the default. In Advanced:

- **Codecs**: the same list as Settings > Audio. Drag to reorder. The order applies at once to all accounts, because
  simple-phone accepts codecs only for the whole endpoint, so changing it reconnects. With none chosen, PCMA and PCMU
  apply.
- **DTMF**: how digits are sent on the call: RFC 4733 (the most accepted), SIP INFO, or in-band (tones in the audio).
- **Ringtone**: Sonare's own (generated), Silent, or a WAV file of yours. If the file is missing, Sonare's ringtone applies.
- **Answer after (s)**, 0 to 30: with "Auto answer" on, the call rings for that long, then is answered. If the caller
  gives up first, nothing is answered. 0 answers right away.

On import, an unknown DTMF mode goes back to RFC 4733, and a WAV file that does not exist goes back to Sonare's
ringtone.

Import accepts accounts with no id or no password. Each gets a new id. A Register account's password becomes a
variable: the file's `${NAME}`, or one named after the account (`Alfa Support` becomes `${ALFA_SUPPORT_PASSWORD}`).
A missing variable is created as an empty secret: fill it in Settings > Variables. The import message says how many
accounts still wait. A password typed in the editor can be a `${NAME}` too. When the account opens, a stored
password that is exactly one `${NAME}` is replaced by that variable.

To edit several accounts, tick them in the list (or **Select all** for what the filter shows), then **Edit selected**.
Server, domain, port, password and on/off apply to all of them; an empty field keeps each account's value. The
accounts reconnect as after a single edit.

## Scripts

Test flows made of steps: call, wait, DTMF, check quality, repeat, and so on. They run by hand, by interval, by cron,
when a call arrives, when an account registers, or after another script. They dial only authorized destinations.
In the editor, drag a step card onto another to change the order; the trigger stays first.

### Triggers

| Mode      | When it runs                                                                                                    |
| --------- | --------------------------------------------------------------------------------------------------------------- |
| Register  | Once each time the chosen account (or any one) registers. Renewing the registration does not count              |
| After     | After the named script ends (and passed, unless you turn that off), waiting N seconds                           |

In **After**, an empty script field runs the script after Sonare opens. A script waiting its turn stays in the queue:
only one run goes at a time. A chain of **After** that goes past 5 scripts in a row (A after B, B after A) stops, so a
loop does not run forever.

### Compare runs

Open a run and its **Compare** tab, then choose another run of the same script. The table shows the result, duration,
calls, quality and each step side by side, and the rows that differ stand out.

### Speak and Listen

Steps from the Audio group, for the open call:

- **Speak** says the text (accepts `${variable}`) with the Piper voice chosen in Settings › Voice.
- **Listen** waits up to 60 s for the other side's next speech, transcribes it with Whisper, and stores the text in
  the variable (default `fala`). With **Must contain** (no capitals or accents), the step fails if the phrase does not
  come, or goes to the label set in **If it does not contain, go to**. The heard text appears only in the run log, on
  this computer.

Both need the `voz` extra (`uv sync --extra voz`) and a model that **you** downloaded. Sonare never downloads
anything. Without the extra, the steps show the warning "Install Sonare with the voz extra", and the run fails at that
step with the same message. On Python 3.15 the engines have no build yet, so the extra installs none: the warning then
says so ("use Python 3.14").

## Logs and Tools

- **Logs**: All, Errors, SIP, RTP and DTMF. Search, account filter, pause, copy and clear. The chosen line shows the
  whole SIP message and the likely cause of the error.
- **Tools**: pick one in the menu at the left: OPTIONS, URI, SDP and message inspectors, SIP codes, DNS, dial plan.
- **Network** (in Tools): DNS and TCP; **Test TLS** shows the certificate or why it was refused;
  **Test NAT** asks a STUN server you type how it sees this machine.
- **Trace** (in Tools): paste SIP messages from sngrep, ngrep or an Asterisk log, or open a `.pcap`
  or `.pcapng` (SIP over UDP or TCP, not TLS), and see the ladder and what stands out. Nothing leaves this
  machine.
- **Compare** (a tab of an ended call in History): choose another call and see both ladders side by side,
  with a table of what differs: the answer, the messages, timings, codecs, media address and headers.
- **Calculators** (a group in Tools): bandwidth per codec and a table of all codecs, trunks for a load (Erlang B),
  MOS for a given delay, jitter and loss, SIP retransmission timers, the digest response of a 401 or 407, and
  subnets. Fill one and press **Calculate** or Enter.
- **Findings**: the Log tab of a call lists what stands out in it: retransmissions, a private address in the
  SDP sent to a public peer, SIP rewritten on the way (the SIP ALG of a router), repeated authentication, the
  refusal and a slow start of ringing.
- **SDP** (a tab of a call in History): each offer beside its answer, with what changed standing out.
- **Export all in a .zip** (the "…" of an ended call): summary, ladder, SIP messages, `.pcap`, report and the
  log lines around the call. Credentials, notes and tags stay out; numbers and addresses stay in. The log is
  there only for calls of this session.
- An ended call also exports as a **SIPp scenario**, a starting point to repeat it outside Sonare.

## Settings

| Section         | What it keeps                                                                                                                                          |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Variables       | `${name}` for numbers, headers, webhooks and scripts; environments; secrets in the keyring                                                             |
| Audio           | Devices, gains, test tone, echo canceller, simulated packet loss, codecs, key tones, early media                                                       |
| Network and NAT | SIP and RTP ports, interface, transport, User-Agent, STUN, public address                                                                              |
| Recording       | When to record, folder, file name, retention (automatic off by default), packet capture                                                                |
| Voice           | Piper `.onnx` voice file (Speak), Whisper model and speech language (Listen)                                                                           |
| Webhooks        | JSON POST signed with HMAC-SHA256 to the registered URLs                                                                                               |
| General         | Language, window (start with the system, minimized, close to tray, always on top), new version, global shortcuts, keep alive, MOS alert, typing notice |
| Appearance      | Theme, base color, accent, radius, scale                                                                                                               |

### Simulate packet loss (Settings › Audio)

Two sliders throw away part of the audio **received** and **sent**, on every call, to hear how a bad network sounds.
Saving reconnects the accounts. While either is above 0, a warning icon stays in the header.

### Variables (Settings › Variables)

The **Environment** card picks the environment in use, or creates one with **New environment**. The table lists each
variable with its name, its value in that environment and its type. Type a value right in the table and it is stored.
In an environment other than Default, an empty value shows the Default one in grey, and that one applies. A secret never shows
its value: the field says "in the keychain" or "not set", and **Set** opens the editor to type it. The row buttons copy
the `${name}` reference, edit (rename, change the value) and delete (asks first). A variable used by an account or a
script says where, and is flagged when it has no value in the environment in use. The search field and the type tabs
narrow the list.

### Window (Settings › General)

These take effect at once, without Save, and are kept on this computer.

- **Start with the system**: on Linux it writes `~/.config/autostart/sonare.desktop` (or under `XDG_CONFIG_HOME`);
  turning it off deletes the file. On Windows it uses the user's Run key. On macOS it does not work yet, and the switch
  stays off.
- **Check for a new version**: off by default. When on, Sonare asks GitHub for the latest version each time it opens.
  A newer one shows a notice on Home with a Download button, which opens the version's page in the browser. Nothing
  installs on its own. **Check now**, beside the switch, asks once even with the switch off, and says in place
  whether you are up to date, a newer version exists or it could not check. Help > Check for updates does the same.
- **Start minimized**: on opening, the window is minimized once.
- **Close to tray**: closing the window only hides it, and Sonare stays active (calls, registration). It turns on only
  if the tray icon is active. Otherwise the switch stays off and says why. "Open Sonare" in the tray, a click on the
  notification, and Answer bring the window back. "Quit" in the tray really closes it.
- **Always on top**: the same item as in the View menu. It is now kept and reapplied on opening.

Without "Close to tray", closing the window quits Sonare. The window closes at once; the SIP engine stops after it.

- **Global shortcuts**: off by default. Ctrl+Alt+A answers, Ctrl+Alt+H hangs up and Ctrl+Alt+S shows the window, from
  any app. Not available on Wayland. On Windows, AltGr counts as Ctrl+Alt: while they are on, AltGr+A, H and S do not
  type a character.

### Export and import the configuration

**Export...** and **Import...** sit at the bottom of the Settings section list. **config.toml** is a section of its own.

**Export...** writes one `.zip` with everything that is configuration:

| File                | Content                                                                                                              |
| ------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `manifest.toml`     | Format, format version, Sonare version, date                                                                         |
| `config.toml`       | Preferences, appearance, language, fixed phone, Home layout, accounts, variables, webhooks                           |
| `contacts.toml`     | Contacts                                                                                                             |
| `scripts/<id>.json` | One script per file, the same JSON as Scripts > Export                                                               |

The files are TOML, and you can open and edit them by hand. Account passwords and secret-type variable values stay in
this machine's keyring, and the notice says how many stayed out. To take them, turn on **Take the passwords along** in
the export and type a passphrase of at least 12 characters: they go encrypted in `secrets.enc`. Whoever loses the
passphrase types the passwords again. The recording folder is not exported, since it is a path on this machine.
History, messages, recordings and the authorized destinations of scripts are not part of the configuration.

**Import...** reads the `.zip`, validates everything, and shows a summary before writing. You confirm:

- **Merges, does not replace**: items with the same id (account, webhook, script, variable) or the same number
  (contact) are updated. New items come in. Nothing is deleted.
- New accounts, webhooks and scripts come in **off**. An existing one whose server, URL or steps changed also turns
  off, so turn on again the ones you recognize. The on switches and the automatic answer of existing items stay as they
  are here.
- An imported contact does not subscribe to presence or BLF.
- Before writing, Sonare keeps a copy of the current configuration in `backups/` (in the data folder), in the same
  format, and rehearses the write on a copy of the database. A corrupted file, one that is too large, one with a
  suspicious path, one of a newer format, or one with an invalid preference is refused without changing anything. An
  invalid item (an account with a wrong field, for example) is left out and listed in the summary.
- A file with encrypted passwords asks for the passphrase. Empty imports the rest without them. Passwords already on this
  machine stay as they are. If a file of the `.zip` was edited after the export, the passwords do not open.
- `.zip` files of JSON from versions 0.0.x are still accepted.

The imported language takes effect at the next opening.

### Edit config.toml

Settings › **config.toml** (or **Edit config.toml** in the menu under the app name) shows the same `config.toml` as an export, with no passwords and
no secret values. Edit it there and use **Save** or Ctrl+S. A line with an error is marked, and Save waits until it is
fixed. As you type, the editor suggests tables, options and values; Ctrl+Space asks for them.

Saving works like an import: the same checks, the same question and the same backup. What you edited is merged. Deleting
a line deletes nothing, and turning an account on or off happens in Accounts. If a setting changed on another page
meanwhile, **Discard** loads the text again.

**Open in another app** writes the file to the data folder and opens it in your editor. **Reload config.toml** then
reads it back.

## Shortcuts

Ctrl+/ (or Help > Shortcuts) shows this list. Call keys act on the active call: the answered one, otherwise the ringing
one, otherwise the most recent. With no call, they do nothing.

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

The zoom moves through the Appearance panel's scales (90%, 100%, 110%, 125%), and the choice is saved.

## Command palette

Ctrl+K (or the search button in the header) opens the palette. Type to filter, and press Enter to run an item.

- **Go to**: each page and each Settings section (Settings › Audio, Network and NAT, Recording...).
- **Phone**: Call a number..., Open the phone, Redial. During a call, also Answer (if ringing), Hang up, Mute, Hold,
  Keypad and Transfer.
- **Actions**: New account, New contact, New script, import and export, Reconnect accounts, Shortcuts, About Sonare,
  and Quit.

Text typed in the palette that matches no command becomes a "Call <text>" line, the same path as the dialer. You can also
choose **Call a number...**: a dialog asks for the number, extension or SIP URI.

## Menus

- **File**: New account, New contact, New script, Import contacts, import and export of accounts or everything,
  **Reconnect accounts** (restarts the engine with the same preferences; accounts reopen and register again; with a call
  in progress, it asks first because the call drops), Settings, Quit.
- **View**: the pages, side bar, theme, Zoom in, Zoom out, Normal zoom, Full screen, and Always on top (app window only;
  saved).
- **Call**: Open the phone, Repeat the last, See the calls, Answer, Hang up, Mute, Hold, Keypad (opens the dialer on the
  keys) and Transfer. The call items are off with no call. Also the Do not disturb, Auto answer and Record modes (the
  first two apply to the outgoing account).
- **Help**: Shortcuts, **Check for updates** (opens Settings > General and asks once) and **About Sonare**, with the versions of Sonare and simple-phone, Python, the system, and the
  data folder.
