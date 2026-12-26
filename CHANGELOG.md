# Changelog

## 0.0.38

- In a call, in-band and RFC 4733 digits sent close together all arrive. Some were lost before. simple-phone 0.1.38.
- **Call again** in History, the call button of a contact in Home and the contacts of the dialer dial that number. They
  dialed the last number you had called.
- Settings > General > Language shows the language you chose while the old one is still in use.
- Ardor 0.0.58.

## 0.0.37

- Contacts, Messages, Logs, Accounts, Scripts and Settings > Variables: with nothing to show, the message sits on the
  page background, without the gray card, as in History. In Accounts and Scripts it takes the whole page.
- Tools: every tool is in one menu at the left, with the calculators as a group of it. The tabs on top are gone.
- History opens faster: the list draws 60 calls and adds more as it scrolls.
- Enter answers the dialogs that ask for a text, such as New conversation. It used to cancel them.
- Ardor 0.0.55.

## 0.0.36

- Export the configuration: **Take the passwords along** puts the passwords in the `.zip`, encrypted with a passphrase.
  The import asks for the passphrase and fills in the passwords this machine does not have. Off by default.
- Windows: the tray icon is Ardor's.
- Ardor 0.0.53.

## 0.0.35

- Settings > Recording: **Hide the digits typed in the call** replaces each DTMF digit with "x" in the report and the
  `.zip`. It is off by default.
- Narrow window: the Sonare icon is at the top and opens the app menu, and the bottom menu has more room around the
  items.
- History: in a medium window the list or the open call takes the whole page. They used to share it, and the list
  was cut.
- AppImage: it opens on an X11 desktop that lacks the `libxcb-cursor` family of libraries. They now come inside it.
- AppImage: starting with the system and changing the profile open the `.AppImage` file. They used to point at the
  temporary folder it runs from.
- Windows: with "Close to tray" on, closing the window froze Sonare. It now goes to the tray.
- Windows: the global shortcuts work, also with Sonare in the tray or minimized, and the app in focus no longer
  receives those keys. When another app already uses one of them, the notice says so.
- Windows: "Start with the system" now opens the installed app and the portable `.zip`.
- Windows: File > Quit and changing the profile froze Sonare. Both work, with Ardor 0.0.52.
- An account on a port other than 5060, or on TCP or TLS, calls through its own server, port and transport. Calls used
  to go to port 5060 over UDP. An outbound proxy filled in only for this can be removed. simple-phone 0.1.37.

## 0.0.34

- History: the ladder shows every DTMF digit, sent and received, with its method (RFC 4733, SIP INFO or in-band) and
  how long it lasted. Digits sent by a script show too.
- The report and the `.zip` of a call list those digits. A PIN typed during the call goes in them.
- History: **Export as PCAP (with audio)** writes the SIP and the RTP of a call in one file, and Wireshark plays it. Turn
  on "Keep the audio packets of each call" in Settings > Recording first. It is off by default and keeps the last 5
  calls in memory until Sonare quits.
- simple-phone 0.1.36. A sound playing in a call goes on after a hold, and the audio comes back when both sides had
  held the call.
- Ardor 0.0.51. On Linux the notifications are Ardor's too, with Answer and Decline.
- History: clearing old calls also drops their audio packets from memory.

## 0.0.33

- Narrow window: Sonare works down to 360 px wide. Below 768 px the menu goes to the bottom: Home, History, Phone,
  Contacts and More, which has the profile and the other pages.
- Narrow window: the phone takes the whole screen. A ringing call or another page shows in front of it.
- Phone: during a call it shows who the call is with and its state. A click opens the call.
- Narrow window: History shows the list or the open call, one at a time.
- Ardor 0.0.50. On Linux the tray is Ardor's, and installing no longer needs the cairo and GObject libraries.
- The notification of a ringing call leaves the screen when Sonare quits.
- Linux: Do not disturb in the tray is disabled while no account is active.
- The card of a ringing call stays in sight when the page is scrolled, also with more than one ringing.
- History: a long name in the row of the current call no longer runs under its state.

## 0.0.32

- Scripts: the CSV of a run follows the interface language, columns and number format. In English it now has
  commas between columns and a decimal point; in Portuguese it stays with `;` and a decimal comma.
- Scripts: that file is now named `sonare-run-N.csv`, and its result column says Answered or Not answered.
- Scripts: the sample text of the Speak step follows the interface language.
- Scripts: text that comes from the network no longer becomes a formula in that CSV.
- Settings: the message for a STUN server that does not respond shows in English when the interface is in
  English.

## 0.0.31

- Ardor 0.0.48. Menus longer than the window scroll, so their last items can be reached. Text longer than its
  table column ends in "…".
- Windows: the installer and the portable zip no longer carry Qt, which Sonare does not use there.
- Tools > Codes: "Probable cause" shows in English when the interface is in English.
- README: a Tools section.

## 0.0.30

- Sonare is on PyPI: `uvx sonare` runs it, `uv tool install sonare` installs it.
- Tools > Calculators: one calculator at a time, picked from a list at the left. Each has a **Calculate**
  button, and Enter works too.
- Notifications show the Sonare icon, not the Python one. The tray uses the same icon.
- New pictures in the README and the docs.

## 0.0.29

- Ardor 0.0.46. The menu bar, the sidebar with the Sonare menu, the content panel and the status bar are now
  Ardor's own. Everything stays in the same place.

## 0.0.28

- Calls: **Play audio** sends a WAV to the other side during a call, and **Stop audio** ends it.
- Calls: new **Text** tab for real-time text (RTT). What the other side types shows as it is typed, and
  you can answer. Turn on Real-time text in the account.
- Messages: a conversation shows "typing…" while the other side writes, and tells the other side when you
  write. Turn yours off in Settings > General.
- Scripts: new **Compare** tab on a run. Choose another run of the script and see what changed in the
  result, the quality and the steps.
- Settings > Audio: **Simulate packet loss** throws away part of the audio received or sent, to hear a bad
  network. A warning stays in the header while it is on.
- Settings > config.toml: the editor colours the text and suggests tables, options and their values as you
  type, or with Ctrl+Space.
- Home: the button of the "Do not disturb is on" alert said "Hang up". It now says "Turn off".
- Security: the SIP trace, its copies and exports, and the logs now also hide SRTP keys, the ICE password
  and an authentication answer inside a log line. Before, they kept them. If you shared a report, a .zip
  or a .pcap of a call, check it for `a=crypto` and `a=ice-pwd`.
- Measured values (MOS, jitter, loss, times) follow the language of the app: 4.20 in English, 4,20 in
  Portuguese.
- Ardor 0.0.45.

## 0.0.27

- Every page has a title at the top, with its actions beside it. Table rows answer to the mouse, and the
  keypad digits show their letters.
- Accounts: a new account asks for server, user and password. The rest is under **Advanced**, which says
  how many options you changed.
- Recordings keep each side on its own channel. In History, the player draws one track per side: click to
  jump, mute the side you want.
- History: during a call, bars show how loud each side is, and **Volume** is beside them. Account, period
  and direction moved into **Filters**. The list can be saved as a CSV.
- Settings: edit **config.toml** inside Sonare. Errors are marked on the line, and saving asks first and
  keeps a copy.
- Attended transfer: the call a transfer starts now shows in Sonare, on both sides, with its ladder
  and Hang up. It does not ring, because it arrives already answered.
- Accounts: a TLS connection that is refused shows the reason in the account, like an invalid
  certificate, instead of only 503.
- simple-phone 0.1.35.

## 0.0.26

- History: new **Compare** tab on an ended call. Choose another call and see both ladders side by
  side, with a table of what differs.
- History: new **SDP** tab. Each offer beside its answer: codecs, packet time, direction, address,
  port and protocol, with what changed standing out.
- History: **Export all in a .zip** puts the summary, ladder, SIP messages, `.pcap`, log and report of
  a call in one file, without credentials.
- History: the Log tab of a call warns when something on the way rewrites SIP, like the SIP ALG of a
  router.
- Tools > Trace: opens `.pcapng` too, and reads SIP over TCP and over IPv6.

## 0.0.25

- History: an ended call exports its SIP messages as a `.pcap` that Wireshark opens. It holds what
  Sonare saw, without credentials; it is not a network capture.
- History: the Log tab of a call lists what stands out: retransmissions, a private address in the SDP
  sent to a public peer, repeated authentication, the refusal, a slow start of ringing.
- History: an ended call exports as a SIPp scenario.
- Tools: new **Trace** tab. Paste SIP messages from sngrep, ngrep or an Asterisk log, or open a
  `.pcap`, and see the ladder.
- Tools > Network: **Test TLS** (the certificate, or why it was refused) and **Test NAT** (how a STUN
  server sees this machine).
- Tools > Calculators: MOS for a delay, jitter and loss; SIP timers; digest response; subnet; a
  table of all codecs.
- Accounts: the SRTP help says it needs TLS transport. Without TLS the call is refused.
- Ardor 0.0.43.
- `packaging/aur/PKGBUILD` for an AUR package that installs the AppImage.

## 0.0.24

- Accounts: two new options, off by default. **Detect who answered (AMD)** writes the verdict of a
  made call to Logs; **Real-time text (RTT)** offers a text stream and shows what arrived in Logs
  when the call ends.
- The Windows installer's last page offers to open Sonare.

## 0.0.23

- Scripts: drag a step card onto another to reorder the flow.
- Fixed: on a Linux without a display Sonare ends with a message that points to `--web`, instead
  of crashing; with `QT_QPA_PLATFORM=offscreen` the window no longer traps.
- The tray turns off quietly when there is no display.
- Fixed: quitting printed a traceback from the tray library on Linux.

## 0.0.22

- Fixed: switching profile reopens Sonare with the same command-line options (`--web`, `--port`).
- Fixed: giving a value to a secret variable registers again the accounts whose password is it.
- Accounts: each row checkbox has a name for screen readers.

## 0.0.21

- Ardor 0.0.42 and simple-phone 0.1.34.

## 0.0.20

- Ardor 0.0.41. The "MOS by day" chart on Home shows the values on the Y axis.

## 0.0.19

- The app name in the sidebar shows a small arrows icon: it opens the menu.
- Docs: notes about what was not tested are gone; open tasks are in the issues.

## 0.0.18

- The dependency audit ignores CVE-2026-137940 (Pillow `ImageMath`): no fixed Pillow exists and
  Sonare does not use that function. It stopped the 0.0.17 release.

## 0.0.17 · tagged, no release (the audit failed)

- Fixed: hovering the app name in the sidebar highlighted only part of it.
- simple-phone 0.1.33, the version the 0.0.16 packages already carried.
- The AppImage and the Windows packages install the locked versions, the ones the tests ran on.

## 0.0.16

- Profiles: separate sets of accounts, contacts, settings, history and recordings, switched from
  the app-name menu. Passwords in the system vault are kept apart per profile.
- History: a long address is cut instead of running over the time.
- README pictures with accounts and data, dark first.
- Ardor 0.0.40: the window and the taskbar show the Sonare icon; numbers follow the interface
  language; closing the window no longer hangs when a message was on its way to the page.

## 0.0.15

- Home: the statistics are cards like the others (success and quality, final SIP codes, MOS by
  day), in the same drag and drop; MOS by account and by destination come in through Add. One
  period switch at the top applies to all of them.
- Fixed: dragging a Home card could leave it duplicated or in the wrong column.
- The app name in the sidebar opens a menu with the everyday commands. Quit is red.
- Fixed: a test that depended on the Python version stopped the 0.0.14 release.
- simple-phone 0.1.32.

## 0.0.14 · tagged, no release (a test failed on Python 3.14)

- Phone keypad: flat keys without borders, larger; keys and the round button grow under the pointer.
- Home and Dashboard are one page: the statistics sit under the Home cards.
- Accounts: import files with no id or no password (a `${NAME_PASSWORD}` secret variable is created
  to fill later); edit several accounts at once.
- Settings: Export, Import and Open config.toml at the bottom of the section list; a new Variables
  page; "Check now" for a new version.
- Tools › Calculators: bandwidth per codec and trunks for a load (Erlang B).
- Global shortcuts (off by default): answer, hang up and show the window from any app.
- Linux AppImage and a portable Windows zip in each release.
- Quit no longer freezes the window while the SIP engine stops.
- Rows, tabs and menu entries underline under the pointer and dip when pressed.
- Fixed: "Accounts ready" counted only registered accounts; MOS by account and by destination
  showed an empty card; Settings › Voice asked to install an extra that was already installed.

## 0.0.13

The first release with files: Windows installer (.msi), wheel and sdist.

- Documentation in English first, with screenshots in the README; the Portuguese one lives in
  `docs/pt-BR/`.
- The direct account's label follows the interface language (it showed in Portuguese under English).
- An accounts file nested too deep is refused on any Python build.
- The `publish` workflow builds on GitHub: system libraries for the check, the license file and
  one source-only dependency for the installer.

## 0.0.12 · tagged, no release (the workflow failed)

- New version notice, off by default (Settings › General): shows on Home and opens the release page.
- Windows installer (.msi) and a GitHub release for each `vX.Y.Z` tag (`publish` workflow).
- Dashboard in the side menu (success rate, MOS, charts by period).
- Logs shows the PJSIP errors and warnings; a refused TLS certificate shows with its cause.
- Settings › Network only offers the transports the installed simple-phone supports.
- pt-BR: right gender and number ("Todas as chamadas", "Todos os scripts", account "Desligada").
- simple-phone 0.1.31: new SIP engine (PJSIP 2.18, since 0.1.30); nothing changes in how Sonare is used.
- The `voz` extra installs on any Python; on 3.15 it comes without the voice engines, until ONNX Runtime
  publishes the wheel.
- Tools › Engine shows the transports in the build. The documentation said there was no TLS; there is.
- simple-phone 0.1.29: closing and reopening the same account quickly works directly; the Sonare
  workaround is gone.

## 0.0.11

- English code: interface texts, comments, docstrings, logs and technical errors. Portuguese became the
  `locale/pt-BR` catalog.
- `t(text, ctx=...)`: the same English with different translations ("Missed" on a badge, "Missed" in the
  total; "Call" as a noun and as a verb).
- Logs, technical errors and engine command names always in English, whatever the screen language
  (origins: account, call, register, command, ringtone, recording).
- Scripts: Notify steps (system notification) and Webhook (POST with JSON, signed with HMAC when there is
  a secret; the step fails if the response is not 2xx).
- Home: in Customize, cards are dragged between columns, in place of the arrows.
- Narrow SIP ladder: the arrow shows only the method (the address stays in the message), no cut text.
- Scripts: the Registration trigger shows the account name, not the id.
- Contacts: the Monitored card shows a dot with the state, without repeating the number and without
  breaking the line.
- History in a narrow window: the SIP ladder and the message, one under the other, have their own height
  and the detail scrolls, instead of both being squeezed into the same height.
- simple-phone 0.1.28: changing codecs takes effect from the next call, without reconnecting or dropping
  calls; PDD and "Ended by" come from simple-phone (correct even between two accounts of the same app) and
  are kept in the history; each account's RTP range is the one from simple-phone.

## 0.0.10 · unreleased

- Ardor 0.0.36: unread count in Messages in the side bar, Close to tray, recording playing on its own page,
  SIP messages as plain text, full name on hover.
- simple-phone 0.1.26: saving, hanging up or removing an account closes only that one; the calls of the
  other accounts continue.

## 0.0.9 · unreleased

- Ardor 0.0.32 (`pyardor`): Ctrl+K calls what was typed, menu items with keys, Open folder (recordings and
  data), alerts at the bottom center, dividers that stack on their own, fixed phone with saved width, Logs
  pause when scrolling up, Appearance panel translated.
- English is the default language; Portuguese stays in Settings.
- Old calls through the direct account show the label in the current language.

## 0.0.8 · unreleased

- Contacts and Messages: same list header, search and Unread filter in Messages, unread count, bubbles on
  both sides with day and time, undelivered message with its reason and Try again, links between contact,
  conversation and History.
- Fixes: wrong sending account, unread counted in the open conversation, deleted conversation that stayed
  open, contact with a number without a host treated as unknown.
- Narrow window: the open panel fills the height, no double frame in the conversation.

## 0.0.7 · unreleased

- Scripts: Speak (TTS) and Listen (STT, with "must contain") steps, Registration and After triggers.
- Settings › Voice: Piper voice, Whisper model and language; nothing is downloaded on its own.
- Optional `voz` extra (`simple-phone[stt,tts]`).
- Tray on Linux only with AppIndicator.

## 0.0.6 · unreleased

- Recording: player with play, pause, stop and position.
- Call: PDD and "Ended by" in the strip, in the report and in the summary.
- Home: Alerts, Quality and Mode cards.
- Settings › General: start with the system (Linux and Windows), start minimized, always on top saved.
- Dialer: key tones on by default, played instantly by the screen.
- History: direction filter with "Both", no cut text.

## 0.0.5 · unreleased

- History: notes and tags per call (they enter the search), Scripts filter, period (Today, Yesterday, 7 and
  30 days, dates), clear by age and Copy summary.
- Call shortcuts (Ctrl+Enter, Ctrl+E, Ctrl+M, Ctrl+H, Ctrl+T, Ctrl+Shift+R, Ctrl+N, Ctrl+F), Shortcuts list
  taken from the real keys.
- Ctrl+K: Call a number, live call commands and Settings sections.
- Menus: New contact and script, Import contacts, Reconnect accounts, zoom, full screen, always on top,
  complete Call menu and About Sonare.
- Tray on Wayland through PyGObject (needs the system AppIndicator).

## 0.0.4 · unreleased

- Header: Do not disturb bell on all accounts (shows how many are on), light/dark and theme in separate
  buttons.
- Call: when calling or answering, History opens on the call with the ladder; Call becomes Hang up.
- Dividers that can be dragged in Contacts, History, Messages, Logs and between the ladder and the SIP
  message; the size is kept. The fixed phone on the side widens by dragging the corner.
- History: SIP message with highlighting (start line, headers, SDP), aligned avatar and margins, ended call
  with only the buttons that work.
- Accounts: codecs in the editor, DTMF method (RFC 4733, SIP INFO, in-band), call ringtone (default, silent
  or WAV), answer after N seconds. Saving an open account no longer fails.
- Incoming call: decline with 486 or 480, early media (183), key tones, system notification with Answer and
  Decline, tray icon (Open, Do not disturb, Quit).
- Export and import everything in a single file, with `config.toml`, contacts and scripts; validates first,
  makes a safety copy and carries no passwords. Also in the File menu.
- Scripts: templates only in New script. Messages, Logs and Tools with the same header as the other pages.
  Alerts at the bottom, in the center, without covering buttons.
- Language: the one chosen in Settings wins over `SONARE_LANG`; when changed, the app offers to close.

## 0.0.3 · unreleased

- History: ladder and SIP message side by side (one under the other in a narrow card), message in Table or
  Raw with copy, RTP and DTMF lines, call buttons always visible, record in sight and an RTP report that does
  not squeeze in a narrow window.
- Phone: DND, Auto and Record below Call, message button, fixed mode on the side and timer in the header.
- Appearance: the theme button opens the panel with mode, base color, accent, radius, scale and animations.
- Home: Customize (order, column and hidden cards), contact name in recents, state and outgoing account on
  the accounts card, Ctrl+1…9 switches the outgoing account.
- Quit in the File menu, in search and in Ctrl+Q; asks first if there is a call.
- Settings, account editor and script editor: save bar always visible.
- Contacts, Accounts, Scripts and Logs: screens that do not break in a narrow window; denser logs, with copy
  and "See the call"; zoom in the script editor.
- Flat buttons and fields across the whole app.

## 0.0.2 · unreleased

- Home: Keep alive tab with state, latency, OPTIONS history, OPTIONS now button and per-account monitor
  switch.

## 0.0.1 · unreleased

First version.

- SIP accounts: Registration, By IP and Local, several at the same time; direct call by IP or URI; dial plan,
  dialing rules, extra headers, keep alive, OPTIONS test, duplicate, import and export without passwords.
- Calls: floating phone, answer, decline, hold, mute, DTMF, blind and assisted transfer, conference,
  recording, gain and device choice.
- History in SQLite with the signaling and RTP statistics of each call: SIP ladder, log and RTP report next
  to the list.
- Contacts (CSV and vCard) with BLF, SIP messages and calls per contact; Messages page.
- Test scripts with a flow editor, templates, triggers, inputs and summary.
- Logs with likely cause, tools and dashboard.
- Settings by section: variables, audio, network and NAT, recording, webhooks (HMAC-SHA256), appearance;
  configuration exported as .zip without passwords.
- Languages: Portuguese in the code and translation catalogs per folder.
- Passwords in the system keyring; nothing leaves the computer without the user asking.
- Only one window per user; `sonare sip:...` and `tel:...` fill in the dialer.
