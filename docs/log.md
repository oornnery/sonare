# Work log

## 2026-12-26 · 0.0.38: the call buttons dial the right number, Ardor 0.0.58

- Did: Ardor 0.0.58. Since 0.0.57 it refuses a handler whose value parameter has a default.
- Bug: "Call again" in History, the call button of a contact in Home and the contacts of the dialer dialed the last
  outgoing number, because `redial(target='')` kept its default and the value of the button was lost → a handler that
  takes a value has no default → `test_call_again_dials_the_open_call_and_not_the_last_one`,
  `test_the_contact_button_calls_the_contact_and_not_the_last_number`,
  `test_a_contact_in_the_dialer_is_called_and_not_the_last_number`. All use `dial_typed` now.
- Did: Settings > General > Language shows the chosen language (`SettingsState.language`). A control now goes back to
  the value of the app, and the app gave it the language in use.
- Did: badges in both READMEs, and the Python versions in the package metadata, which the Python badge reads.
- Checked: the three tests fail on the old code. 740 tests, lint, types and security.
- Checked: 0.0.38 published. The files match `SHA256SUMS`, GitHub and PyPI; the AppImage and `uvx sonare` open; the
  `PKGBUILD` builds, and the winget manifests pass their schemas.

## 2026-12-24 · 0.0.38: simple-phone 0.1.38, Ardor 0.0.56

- Did: simple-phone 0.1.38, where in-band and RFC 4733 digits sent close together wait for each other. A digit
  refused after waiting comes as `AsyncPhone.Warning`, which the engine already handles, so no code changed.
- Did: Ardor 0.0.56. It fixes Whiteboard, which Sonare does not use.
- Checked: 737 tests, lint, types and security.

## 2026-12-23 · 0.0.37: one side menu for the tools, a faster History

- Did: Tools uses the side menu of Settings (`nav_button` in `desk/panes.py`) for every tool. The calculators are a
  group of the same menu, so there is no second level.
- Did: History draws 60 calls and adds 60 when the scroll reaches the end (`Scroll(on_scroll=)`). It drew all of them,
  up to 500, and opening it kept the window busy for 502 ms with 181 calls. Now 310 ms (medians of 5, Linux, a busy
  machine). Once another page is open, the timer (`pump`) puts the list back to 60.
- Checked: the scrolling that stutters on the development machine. A page with only plain text scrolls at 31 frames
  per second there, like Home and History, with the GPU at 99% from other programs.
- Checked: the 0.0.36 `.zip` on a clean Windows 11 starts with the default accent.
- Checked: pictures of Tools at 1280, 900 and 390 px. 737 tests, lint, types and security.
- Checked: the published 0.0.37. The hashes match on GitHub and PyPI. The AppImage and `uvx sonare` open on Linux, the
  `PKGBUILD` builds, and the winget manifests pass their schemas.

## 2026-12-23 · 0.0.37: one look for the empty screens, Ardor 0.0.55

- Did: the empty detail of Contacts, Messages and Logs, and the empty Variables, left their cards. `.ui-page > .ui-empty`
  makes the empty Accounts and Scripts fill the page.
- Did: Ardor 0.0.55. Text held by `debounce=` now arrives before the click, and Enter answers a `prompt()`.
- Checked: pictures of each empty screen, wide and at 390 px. 733 tests, lint, types and security.

## 2026-12-23 · 0.0.36: encrypted passwords, Ardor's tray on Windows

- Did: `settings/secrets.py` encrypts the passwords of the exported `.zip` with `cryptography` (scrypt and Fernet). The
  payload carries a hash of the other files, so an edited `config.toml` keeps the passwords locked.
- Bug: a locked keyring looked empty, so an import could replace a saved password → `Vault.get` returns None for both →
  `Vault.lacks` raises when the keyring does not answer →
  `test_a_vault_that_does_not_answer_keeps_its_passwords`. An export with the keyring locked says so too →
  `test_export_says_when_the_vault_is_locked`.
- Did: Ardor's tray on Windows. `pystray` stays for macOS; `desktop-notifier` for Windows and macOS, because Ardor's
  notifications have no buttons there.
- Checked: Windows 11 VM, the 0.0.35 `.zip` with this code copied in: close to tray, Open Sonare and Quit from the tray
  menu, a profile switch, and encrypting and decrypting.
- Checked: 729 tests, lint, types and security.
- Checked: the published 0.0.36. The hashes match on GitHub and PyPI. On Windows 11 the `.msi` installs, passes close to
  tray, Open Sonare and Quit from the tray menu, and uninstalls. The AppImage and `uvx sonare` open on Linux, the
  `PKGBUILD` builds, and the winget manifests pass `winget validate`.

## 2026-12-23 · 0.0.36: Ardor 0.0.53

- Did: Ardor 0.0.53. Its change to `open_window()` does not reach Sonare, which has one window.
- Checked: 723 tests, lint, types and security. `--screenshot` ends in 4 s with "Close to tray" on.

## 2026-12-23 · 0.0.35: hidden digits, AppImage on X11, a real PBX

- Did: `diagnostics/mask.py` replaces the DTMF digits in the report and the `.zip` when `Prefs.hide_digits` is on: the
  digit list, the SIP INFO bodies and the log lines. Off by default. The other exports keep them.
- Did: the header has the Sonare icon with the app menu in a narrow window; the bottom menu is 68 px high.
- Bug: the sizes of the bottom menu came out smaller than asked → `density='compact'` makes 1rem 14 px → a size asked
  for in pixels is written in pixels.
- Did: a stacked History shows the list or the open call at every width, not only under 48rem.
- Bug: the AppImage did not open on X11 without the xcb-util libraries → PySide6's wheel does not bring them and the
  build computer had them → `packaging/appimage.sh` copies the 7 into it and stops if one is missing.
- Did: the CSS, JavaScript and icons of the package are in `src/sonare/assets/`. `docs/images` stays where it is: the
  PyPI pages of the releases already out link to it. `packaging/` keeps the icons Briefcase and the `PKGBUILD` read.
- Did: `lint.yml` and `test.yml` run on push and pull request; until now the checks ran only on the tag. `publish.yml`
  has a time limit per job and one run at a time per tag.
- Did: README and installation show how to install on Arch with the `PKGBUILD`.
- Checked: `makepkg` builds `sonare-bin` 0.0.34 from the `PKGBUILD` on GitHub.
- Did: winget manifests for 0.0.34 in `packaging/winget`. RFC 0002, a draft, has the scope of the optional AI.
- Bug: on Windows, closing to the tray froze the app → Ardor's window thread waits for `on_close`, and `window('hide')`
  waits for the window thread → fixed in Ardor 0.0.52, so `on_close` hides the window directly →
  `test_close_to_tray_hides_the_window_instead_of_closing_it`.
- Bug: on Windows, File > Quit and a profile switch froze the app → same cause: Ardor closed the window from the handler
  the window was waiting for → fixed in Ardor 0.0.52.
- Checked: Windows 11 VM, the 0.0.34 `.msi` and `.zip` with this code and Ardor 0.0.52 copied in. File > Quit ends in
  3 s and a profile switch reopens on the new profile, in both. In the `.msi`, close to tray and back, also maximized.
- Bug: on Windows the global shortcuts never fired → pynput does not match Ctrl+Alt+letter there → `hotkeys.py` uses
  `RegisterHotKey` on Windows → `tests/test_hotkeys.py`.
- Bug: the packaged Windows app has an empty `sys.executable`, so the login entry was `. -m sonare` and a profile switch
  could not reopen it; in the AppImage it is inside a mount that goes away → `paths.own_command()` serves both →
  `test_reopening_keeps_the_command_line_options`.
- Checked: Windows 11 VM with the 0.0.34 `.msi` (`winget install --manifest`) and `.zip`. Both open and close by the X.
  With the fixes copied in: close to tray, shortcuts from another app, minimized and maximized, the login entry, start
  minimized, and passwords kept apart per profile.
- Checked: the 0.0.35 AppImage reopens on the new profile.
- Checked: 723 tests. On a clean Arch container with an X11 screen, the 0.0.34 AppImage aborted, and opened with
  the 7 libraries added.
- Bug: calls went to port 5060 over UDP whatever the port and transport of the account → simple-phone built the target
  without them → fixed in simple-phone 0.1.37; the account needs no proxy for it.
- Checked: a local Asterisk 22 on ports 25060 and 25061, accounts without a proxy. Over UDP: registration, a call with
  audio both ways, busy (486) and the voicemail notice. Over TLS: registration, a call with SRTP and audio both ways,
  busy. A wrong password (401) and a refused certificate (503, with the reason).
- Checked: the published 0.0.35. The hashes match on GitHub and PyPI. The `.msi` passes Quit, profile switch, close to
  tray and the shortcut that shows the window on Windows 11; the AppImage and `uvx sonare` open on Linux. The winget
  manifests pass `winget validate`.
- RFC: 0002 (draft)

## 2026-12-23 · 0.0.34: DTMF detail and audio in the capture

- Did: simple-phone 0.1.36. `telephony/models.py:Digit` has the time, direction, method and duration of a digit, from the
  library's `DtmfSent`, `Dtmf` and `DtmfEnded`. `press` no longer writes the digit by itself, so it shows once.
- Did: the log line of a sent digit does not say which one, since it may be part of a PIN. The ladder and the report do.
- Did: `telephony/captures.py` keeps the last 5 ended calls when `capture_rtp` is on, and simple-phone's `trace.save`
  writes the `.pcapng`. Memory only: the packets are the audio, SRTP already decrypted. Deleting the call, clearing
  the history or turning the setting off drops them. The `.zip` does not carry them.
- Checked: 713 tests. tshark reads the file of a 21 s local call: 6 SIP messages, two PCMA streams with no loss and the digit.
- Did: Ardor 0.0.51. On Linux `ArdorNotifier` replaces `desktop-notifier`, which stays for Windows and macOS (issue 44).
  The Notify step runs outside the app's handlers, so it goes by the event queue.
- Checked: 715 tests. On a private D-Bus with a stand-in notification service, pressing Answer reached the engine and
  the notification closed when the call was answered.

## 2026-12-23 · 0.0.33: narrow window

- Did: phase 1 of the Android proposal. `ui/narrow.py` has the bottom menu and the More panel (Ardor's `NavItem` and
  `Drawer`); `ui/narrow.css` shows them below 48rem, hides the desktop bars and puts pages and forms in one column.
- Did: the minimum window size is 360×560.
- Did: the server does not know the window width, so `DeskState.phone_page` keeps the page the phone was opened over;
  on another page the phone gets the `aside` class, which only the narrow window hides.
- Bug: the phone is a flex column with a fixed height, so in a low window its tabs shrank to 0 px → children of a
  scrolling column do not shrink (`.dialer > *`) → pictures at 360×560 and 900×560.
- Checked: 704 tests; every page at 390×844, the phone, More and Accounts at 360×640, Home at 700 px, and four
  screens at 1280×800, which stay as they were.
- RFC: 0001 (accepted)
- Did: Ardor 0.0.50. On Linux `ArdorTray` replaces `pystray` and PyGObject, so nothing builds cairo any more. The
  notifications stay with `desktop-notifier`: in 0.0.50 the buttons of Ardor's do not reach the app (issue 44).
- Bug: Ardor calls a method given as a handler with the app state as `self` → tray handlers are plain functions →
  `tests/test_desktop.py:test_linux_tray_runs_and_its_menu_follows_do_not_disturb`.
- Bug: the first run of the publish workflow failed in `test_messages.py`. A test left its app open, and its timer
  used the database of the next tests → a test that opens a `Desk` closes it in a fixture → `tray_desk` in
  `tests/test_desktop.py`.

## 2026-12-23 · 0.0.32: the run CSV in the interface language

- Did: `automation/summary.py:to_csv` and the STUN timeout in `telephony/engine.py` go through `t()`. The sample text of Speak too. The
  separator and the decimal of the CSV follow the language.
- Bug: a SIP reason starting with `=` became a formula in the run CSV; only the History one guarded against it
  → both use `fmt.cell` →
  `tests/test_automation.py:test_run_csv_in_english_has_commas_points_and_no_formula_from_the_network`.
- Checked: 695 tests.

## 2026-12-23 · 0.0.31: Ardor 0.0.48

- Did: our column rule for the docked phone left `ui/shell.css`: `AppShell` does it since 0.0.47.
- Did: the dependency is `pyardor`, without the `qt` extra: Ardor installs Qt along on Linux, and on Windows the
  window is WebView2.
- Did: the README has a Tools section, with a picture of the Trace tab taken by `tests/shots.py`.
- Bug: without Qt on Windows and macOS, a profile switch would close Sonare and not open it again: `app.py`
  reopened it with `QProcess` → before a dependency goes, search the code for its imports → now `subprocess`,
  `tests/test_app.py:test_sonare_opens_again_where_qt_is_not_installed`. Found before the release.
- Checked: 694 tests; Home and History with the phone docked.
- Left: Ardor's own tray and notifications, issue 44.

## 2026-12-23 · 0.0.30: PyPI, calculators apart

- Did: the `publish` workflow has a `pypi` job: it takes the wheel and the sdist of the GitHub Release and
  publishes them with Trusted Publishing, so no token is stored.
- Did: `README.md` uses full addresses for links and images, because PyPI shows it outside the repository.
- Did: `tests/shots.py` takes the README pictures again, with made-up data and the fake engine of the tests.
- Did: `tools/sipcalc.py:calculators_tab` shows one calculator at a time and each answers on Calculate; an edit
  hides the old result, so it never stands beside other values.
- Bug: notifications showed the Python logo: `DesktopNotifier` was made without `app_icon` and has its own
  default → give the library our icon →
  `tests/test_desktop.py:test_notifications_carry_the_sonare_icon`. The tray reads the same `ui/icon.png`.
- Bug: `uv build` in a working folder put any file lying there in the sdist → hatch packs all that git does not
  ignore → the sdist now names what goes in (`only-include`).
- Checked: 693 tests; each calculator in the app; the icon of a notification and of the tray on Hyprland;
  the contents of the wheel and the sdist; `twine check` on both.

## 2026-12-23 · 0.0.29: the window frame is Ardor's

- Did: `ui/views.py` uses `AppShell`, `SidebarInset` and `Sidebar(menu=)` from Ardor 0.0.46; our own brand
  button and the frame rules in `ui/shell.css` are gone.
- Did: `debounce=0` left the config.toml editor: Ardor now sends the current text with each question.
- Bug: with the phone docked, the status bar stopped at the content panel → `AppShell` declares two columns and
  the phone is a third → one rule in `ui/shell.css`; reported to Ardor.
- Checked: 690 tests; in the app, in web mode: Sonare menu, collapsed sidebar, phone floating and docked, a
  900 px window, light and dark, and the editor suggestions.

## 2026-12-22 · 0.0.28: WAV and text in the call, typing notice, run comparison, packet loss, editor suggestions

- Did: `desk/live.py` sends a WAV and real-time text into a call. The journal keeps the text in memory, one
  line at a time, and `\b` erases, as RFC 4103 asks.
- Did: typing notice (RFC 3994) in `contacts/messages.py`: sent at the first key, renewed each 60 s, ended
  after 15 s without a key. A received one expires after 120 s.
- Did: `automation/runs_compare.py` compares two runs with the table of `diagnostics/compare.py`.
- Did: `settings/suggest.py` suggests tables, keys and values for config.toml, from the same dataclasses the
  import checks.
- Checked: in the app, in web mode, a call to a local phone: its text showed, ours arrived there, and with 20%
  of the sent audio thrown away it measured MOS 2.51. The Compare tab, and the suggestions in the editor.
- Bug: suggestions came from old text → `CodeEditor` holds the text back 300 ms and asks before sending it →
  `debounce=0`; reported to Ardor.
- Did: Ardor 0.0.45, which colours TOML in `CodeEditor`; seen in light and dark.
- Did: code the libraries already have is gone: secrets are hidden by `simple_phone.redact`, measured values are
  written by `ardor.format_number` (`fmt.py`), and the run tables are Ardor's `Table`.
- Bug: SRTP keys, `a=ice-pwd` and an Authorization answer inside a log line reached the database, the
  reports and the .pcap → our own regex knew only the Authorization header and passwords → `redact`, and
  `test_exports_hide_media_keys_and_a_credential_inside_a_log_line`. Calls saved before keep them in the
  local database; they are hidden when shown, copied or exported.

## 2026-12-22 · 0.0.27: page titles, two-track recordings, config.toml editor

- Did: `desk/panes.py:page_top` gives every page the same title, description and actions.
- Did: the account form splits into essentials and Advanced; a save error opens Advanced, so the field
  with the problem is on screen.
- Did: calls record with `mix='stereo'` (received left, sent right). `telephony/waveform.py` reads the
  shape and `ui/player.js` mutes a side with Web Audio.
- Did: `call.levels()` is asked four times a second, only with History open on an answered call.
- Did: Settings > config.toml. Saving goes through the import (`settings/transfer.py`), so the checks,
  the question and the backup are the same.
- Did: History filters in a popover, and a CSV of the list. A cell that starts like a formula gets a `'`,
  because the SIP reason comes from the network.
- Checked: in the app, in web mode, a real call to a local phone sending noise: levels, volume, recording
  and its two tracks. In QtWebEngine, Web Audio hears a `file://` recording (peak 0.15).
- Bug: `CodeEditor(height='55vh')` broke the page → `height` takes px, rem, em, ch and vw only → the
  three editor tests in `test_settings`.

## 2026-12-22 · 0.0.27: issues 10 and 17, simple-phone 0.1.35

- Did: the engine takes `AsyncPhone.Transferred` and marks the call `transferred`; `CallInfo.ringing`
  says who waits for an answer, so that call opens live instead of ringing or starting a script.
- Did: issue 17 needed no code: simple-phone puts the TLS reason in the REGISTER result.
- Checked: on the real engine, Alice, Bob and Carol: after the transfer Alice and Carol are in a call,
  Alice hangs up and both records close. A TLS server here with a self-signed certificate: the account
  error says `503 SSL certificate verification error (PJSIP_TLS_ECERTVERIF)`.
- Left: issues 35 and 36 wait for the next simple-phone (its issues 28 and 29); Pillow still has no
  fixed version (issue 28).

## 2026-12-22 · 0.0.26: SDP tab, call package, SIP ALG warning

- Did: History > SDP (`diagnostics/negotiation.py`) pairs offers with answers by CSeq and by the side
  that asked, so authentication, hold and an INVITE without SDP come out right.
- Did: `diagnostics/package.py` puts a call's exports in one `.zip`. Credentials, notes, tags and the
  recording path stay out, and only the log lines around the call go in.
- Did: `findings.py` compares the Via sent with the Via in the answer. Why: NAT alone only adds
  `received` and `rport`; a changed host or port means something edits SIP.
- Checked: `task check`, 659 passed. In the app, in web mode: the SDP tab and the call menu.
- Left: asked simple-phone for the transfer event, DTMF detail, RTP capture, codecs per call and
  echo delay.

## 2026-12-22 · 0.0.26: issues 37 and 38

- Did: `diagnostics/capture.py` reads `.pcap` and `.pcapng`, UDP and TCP (segments joined by
  Content-Length, bytes sent again dropped), IPv4 and IPv6; the text parser stays in `trace.py`.
- Did: History > Compare (`diagnostics/compare.py`, `ui/history_compare.py`): a table of what
  differs and both ladders; `ladder()` takes a key prefix so two fit on one screen.
- Checked: `task check`. A pcapng made by `editcap` from Sonare's own export read back the same
  four messages; `tshark` read the pcapng the TCP test builds. In the app, in web mode: two seeded
  calls compared, the differing rows stood out.
- Left: issues 35 and 36 were sent to the simple-phone session; they wait for it.

## 2026-12-22 · 0.0.25: diagnostic tools

- Did: call findings (`diagnostics/findings.py`), trace import from text and `.pcap`
  (`diagnostics/trace.py`, Tools > Trace), SIPp export (`diagnostics/sipp.py`), TLS and STUN tests
  (`tools/net.py`), MOS, timers, digest and subnet (`tools/formulas.py`, `tools/sipcalc.py`), codec
  table. Standard library only.
- Checked: `task check`, 651 passed. In the app, in web mode: the calculators, and a pasted trace
  drew the ladder with two findings. `tls_check` against a good, an expired and a self-signed
  certificate; `stun` against a public server.
- Left: RTP in the exported pcap and the DTMF event detail need more than simple-phone gives;
  comparing two calls is not done.
- Did: pin `pyardor[qt]>=0.0.43,<0.0.44`; the account checkboxes take their name from
  `Checkbox(aria_label=)` and the CSS that hid the label is gone. Checked: `task check`, 651 passed.

## 2026-12-22 · 0.0.25: issues 19 and 7

- Did: `diagnostics/pcap.py` writes the SIP messages of a call as a `.pcap` (IPv4 and UDP headers
  made here, credentials out). Why: a real capture needs privilege (ADR 0003); this needs nothing.
- Did: the SRTP help says it needs TLS; `local_address` moved to `diagnostics/export.py`.
- Checked: `task check`; `tshark -r` reads the file as SIP (INVITE, 180, 200); on the real engine
  a call with SRTP and no TLS is refused before any INVITE leaves.
- Left: issue 7 still needs a PBX with TLS; issue 20 waits for the choice of an encryption library.

## 2026-12-22 · issues 21 and 28

- Did: `packaging/aur/PKGBUILD` for `sonare-bin`, which installs the release AppImage, the desktop
  entry and the icon. Why: the dependencies are not in the Arch repositories, so nothing is built.
- Checked: `makepkg -f --nodeps` builds the package with the four files in place; `pip-audit`
  without the exception still reports Pillow 13.0.0 with no fixed version.
- Left: publishing to the AUR (needs the owner's AUR account); the hash and `pkgver` change by
  hand on each release.

## 2026-12-22 · issue 10: attended transfer with three local accounts

- Did: `test_attended_transfer_takes_who_transferred_out_of_both_calls`, on the real engine.
- Checked: on the wire the transfer completes (REFER, INVITE with Replaces, BYE to who transferred).
- Bug: the new call of the transferred party and of the target has no `Call` in simple-phone
  0.1.34, so Sonare shows nothing and cannot hang it up → asked simple-phone for it.
- Left: issue 10 stays open until that version is in.

## 2026-12-22 · 0.0.24: issues 16 and 18

- Did: `Account.amd` and `Account.rtt` (off by default) go to simple-phone as `amd=` and `text=`.
  `Call.Amd` becomes a log line; the RTT received becomes one line when the call ends.
- Did: `installer_completion_launch_app = true` for the Briefcase MSI.
- Checked: `task check`; `pytest -m sip`, with a real call that logs the AMD verdict.
- Left: the MSI option is only known from Briefcase's docs; no screen to type RTT.

## 2026-12-22 · 0.0.23: issues 12 and 22

- Bug: the SIGTRAP without a display was Chromium's GPU process on Qt's `offscreen` platform, not
  the tray, notifications or shortcuts (it trapped with the three off) → `prepare_display()` adds
  `--disable-gpu` and the software backend, as Ardor's headless mode does → `test_app`.
- Did: no `DISPLAY` or `WAYLAND_DISPLAY` on Linux ends with a message that points to `--web`;
  `Tray.start` treats any import error of its backend as "no tray".
- Did: `ui/flowdrag.js` sends `[dragged, target, side]`; `drop_step` moves one step and keeps the
  trigger first. The cards never move in the page: the flow is redrawn from the state.
- Bug: pystray's exit callback closes a notification Sonare never shows and D-Bus answers "not
  found" → `Tray.start` makes that `hide` a no-op → seen with a real Ctrl+C: no traceback.
- Checked: `task check`; offscreen run stayed up 20 s; no-display run printed the message; a
  simulated drag in web mode moved the step.

## 2026-12-22 · 0.0.22: issues 13, 14 and 23

- Did: `relaunch_command()` passes `sys.argv[1:]` again; the `sip:` target is already out of it.
- Did: saving a secret variable with a value reopens the enabled accounts whose stored password is
  exactly `${NAME}`.
- Did: the row checkbox in Accounts has a label hidden by CSS. Why: Ardor's `Checkbox` takes no
  `aria_label`.
- Checked: `task check`; the checkbox names read from the page in web mode.

## 2026-12-22 · 0.0.21: Ardor 0.0.42, simple-phone 0.1.34

- Did: pin `pyardor[qt]>=0.0.42,<0.0.43`; the lock takes simple-phone 0.1.34. No code change.
- Checked: `task check`, 626 passed; `pytest -m sip`, 18 passed; the 0.0.20 AppImage opened here,
  every page loaded with no console error.
- Left: simple-phone 0.1.34 does not carry the TLS refusal reason yet (issue 17).

## 2026-12-22 · 0.0.20: Ardor 0.0.41

- Did: pin `pyardor[qt]>=0.0.41,<0.0.42`. No code change: the internal imports kept their paths.
- Charts show Y values by default now; kept on "MOS by day".
- Checked: `task check`, 626 passed; Home seen in a native-window screenshot.

## 2026-12-22 · 0.0.19: menu icon, plainer docs

- Did: a `chevrons-up-down` icon on the sidebar brand button, so it reads as a menu.
- Did: removed the "not checked" notes from the docs, this log and the issue bodies, the owner's
  decision. Feature states did not change; open tasks live in the GitHub issues.
- Checked: `task check`, 626 passed; the 0.0.18 AppImage opened here, pages loaded and a profile
  switch reopened the app.

## 2026-12-21 · 0.0.18: the audit exception

- 0.0.17 was tagged but not released: CVE-2026-137940 (Pillow `ImageMath`) was published between
  the local check and the workflow; every Pillow up to 13.0.0 is affected and none is fixed.
- Did: `pip-audit --ignore-vuln CVE-2026-137940`, the owner's decision. Pillow comes with pystray
  and only draws the tray icon; neither uses `ImageMath`.
- Left: remove the exception when a fixed Pillow is out.

## 2026-12-21 · 0.0.17: the published AppImage checked

- Checked: the 0.0.16 AppImage from the release (checksum OK) opens and stays up; pages open; a
  profile switch inside it closes and reopens on the new profile.
- Found: the AppImage and the Windows packages install without the lock, so 0.0.16 shipped
  simple-phone 0.1.33 while the suite had run on 0.1.32. The suite and the SIP tests pass on 0.1.33.
- Did: the app-name button fills the sidebar width, so the hover covers the name and the version.
- Did: the AppImage installs from `uv export` of the lock; the Windows packages get the same list
  as pip constraints (`PIP_CONSTRAINT`). The Windows side is only proven by the workflow.

## 2026-12-21 · 0.0.16: profiles

Done:

- A profile is its own data folder (`profiles/<name>`; the default is the root). `paths.data_dir()`
  answers for the profile of this run, read once; the single-instance marker and the language stay
  in the root.
- Vault entries of a named profile carry the prefix `profile:<name>:`.
- Switching writes the name, closes Sonare and starts it again (Qt's detached process, before the
  engine stops so the exit guard cannot cut it).

Checked: in web mode, New profile created `profiles/work` with its own database and the first run
closed; the reopened Sonare stayed up on a real display.

Also: Ardor 0.0.36 to 0.0.40 (window icon from `ui/icon.png` or `icon.ico`, `locale=` from the
interface language); the suite passes unchanged. The window icon was not seen on a real window.

## 2026-12-21 · 0.0.15: statistics as Home cards, drag fixed

Done:

- 0.0.14 was tagged but not released: a new test read the Python version through a reference the
  patch did not reach, and failed on 3.14 in the workflow. Fixed; run on 3.14 before the tag.
- The statistics became Home cards in the same drag and drop; a saved layout gets the three default
  ones added once (`home_stats` in the store).
- Drag and drop: the script moved the card's node itself, so the renderer lost track of it. It now
  puts the node back and lets the new order come from the state.
- The app name in the sidebar opens a menu; Quit is red in the menus.

Checked: three drags in a row between columns in web mode, no duplicate; the name menu opens.

## 2026-12-21 · 0.0.14: Home and Dashboard in one, calculators, AppImage

Done:

- The Dashboard page is gone: its statistics sit under the Home cards.
- Accounts: import with no id or no password (the password becomes a `${LABEL_PASSWORD}` secret variable);
  edit several accounts at once.
- Settings: Export, Import and Open config.toml at the bottom of the section list; a Variables page;
  "Check now" for a new version.
- Tools › Calculators: bandwidth per codec; trunks for a load (Erlang B).
- Global shortcuts (off by default): answer, hang up and show the window. Not on Wayland.
- Releases carry a Linux AppImage and a portable Windows `.zip` besides the `.msi`. Nothing is signed.
- Quit no longer freezes the window while the engine stops.
- 620 tests.

## 2026-12-21 · 0.0.12: simple-phone 0.1.30, English as default

Done:

- Code, logs and errors in English; pt-BR became a catalog (`locale/pt-BR`), with `ctx` for gender and number.
- simple-phone 0.1.30 (PJSIP 2.18): codecs changed without a restart, PDD and "Ended by" coming from the
  engine, Settings transports filtered by `capabilities()`.
- Notify and Webhook steps; Home cards draggable; tray and system notification.
- Private repository on GitHub, no CI; `master` only by PR.

Findings:

- The simple-phone Linux wheel has TLS and SRTP; the documentation said it did not. Registration over TLS
  checked with a local server: a self-signed certificate is refused and shows only as 503.
- Mandatory SRTP without TLS does not dial (`PJSIP_ESESSIONINSECURE`).

Later, still on 2026-12-21:

- The Dashboard page got a link in the side menu.
- simple-phone 0.1.31: the `voz` extra installs on any Python.
- Logs shows the PJSIP errors; the refused TLS certificate shows with its cause.
- Tested against a public SIP server (UDP): registration with authentication, a call to an IVR with audio
  received, a call between two accounts with DTMF, cancellation and refusal.
- New version notice (off by default) and the `publish` workflow: Windows installer and a release per tag.
  The `dev` PR went into `master` and the tag `v0.0.12` was created, but the release did not go out: the
  workflow failed the first time and is being fixed on a test branch.
- The installer test run built the `.msi` on the fifth try; 0.0.13 is the release that carries it.
- Main documentation in English; the Portuguese documentation moved to `docs/pt-BR/`. This log is
  English only.

## 2026-12-20 and 2026-12-21 · 0.0.2 to 0.0.11

Versions 0.0.2 to 0.0.11 were work steps, with no tag and no release: the repository's first commit is
already 0.0.11. The detail of each one is in the [CHANGELOG](../CHANGELOG.md).

| Version | What came in                                                                                                   |
| ------- | -------------------------------------------------------------------------------------------------------------- |
| 0.0.2   | Keep alive tab on Home: state, latency and OPTIONS per account                                                 |
| 0.0.3   | Ladder and SIP message side by side, fixed phone on the side, Appearance panel, Customize                      |
| 0.0.4   | Draggable dividers, incoming call options, tray and notification, export everything                            |
| 0.0.5   | Notes, tags and period in History; call shortcuts; Ctrl+K calls; complete menus                                |
| 0.0.6   | Recording player, PDD and "Ended by", Alerts, Quality and Mode cards, window in Settings                       |
| 0.0.7   | Speak and Listen steps, Registration and After triggers, Settings › Voice, `voz` extra                         |
| 0.0.8   | Contacts and Messages redone: search, unread, try again, links between the screens                             |
| 0.0.9   | Ardor 0.0.32; English as the default language                                                                  |
| 0.0.10  | Ardor 0.0.36 (unread in the bar, close to tray); simple-phone 0.1.26                                           |
| 0.0.11  | Code, logs and errors in English; Notify and Webhook steps; draggable cards on Home                            |

## 2026-12-20 · screens redone, languages, real calls

Done:

- Screens redone: Home, History as master-detail (call card, SIP Ladder, Log, RTP Report), Contacts with BLF
  and messages on the contact, Messages, Accounts with types and page-based editor, Scripts with a flow
  editor, Logs with likely cause, Settings by section. Floating phone, menu and shortcuts. The engineering
  mode and the Phone and Diagnostics pages were removed.
- One spacing scale for the whole app; selection with a neutral background, no colored side border.
- Languages: `i18n.py`, catalogs in `locale/`, a test that requires a translation for every marked text. The
  marking of the texts is in progress.
- Security review and fixes: Digest credential out of the database, hardened imports, history and message
  ceilings, authorized destinations for scripts, secret on the single-instance socket.
- Real calls between three local accounts: answer, DTMF, hold, mute, recording, refusal, cancellation,
  MESSAGE, OPTIONS, blind transfer and conference.

Findings:

- simple-phone delivers call events without the call after a transfer; the engine broke in the handler. It
  now ignores them, with a test.
- Transport, codecs, STUN, public address, bind and User-Agent belong to the endpoint, not the account.
- The Ardor card uses 1.5rem by default; mixed with local values it gave three scales on the same screen.

## 2026-12-19 · 0.0.1: foundation and basic telephony

Done:

- Project created (uv, ruff, ty, pytest, bandit, pip-audit, rumdl, taskipy), branch `dev`, no commit yet.
- SIP adapter over simple-phone, state and screens on Ardor, SQLite, password keyring.
- 32 tests: units, the interface without a window over a fake engine, and a real call between two local
  accounts (answer, hold, hang up, history).
- Screens opened in the native window and checked by screenshot: Phone, Accounts, History (dark theme,
  engineering mode) and Settings with a real call ringing (both legs, with Answer and Reject).

Findings:

- The published simple-phone (0.1.25) has no `capabilities()` and no `PortInUse` error family; they exist
  only in the local checkout, not yet committed. The adapter uses the published API.
- Ardor's `Button` does not accept children, and `max_width` does not exist (only `width`). Only the
  screenshot showed it.
- simple-phone is GPL-2.0-or-later: Sonare follows the same license.

## 2026-12-19 · 0.0.1: the rest of the specification

Done, on four parallel fronts (one agent per package, separate files):

- **Core**: new events and commands in the engine (OPTIONS, MESSAGE, presence, devices, recording,
  conference), in-memory journal (`journal.py`), signaling and RTP recorded with the call.
- **Diagnostics** (`diagnostics/`): SIP ladder in its own HTML, message detail, RTP with separate TX and RX,
  logs, exports without credentials.
- **Calls and accounts**: recording, transfers, conference, gain, devices, advanced account options, OPTIONS,
  duplicate, import and export.
- **Contacts and messages** (`contacts/`), **tools and dashboard** (`tools/`), **automations** (`automation/`).
- **Desktop**: single instance, `sip:` and `tel:` from the command line, CI, release by tag, `.desktop`.
- Specification documentation (§20) and four ADRs.

Checked in the native window, with a real call between two local accounts: SIP ladder, message detail, RTP
(233 packets, MOS 4.39), logs, settings, accounts, history, contacts, messages, dashboard and tools.

Findings:

- In a t-string, `{{` is a literal brace: `style={{...}}` came out as text. Only the interface test caught it.
- Ardor's `Tester` releases the file dialog task before queueing the response; the tests wait 50 ms.
- `--screenshot` takes the picture too early for an answered call; the screenshots used a delay in the script.
- `nat_type()` requires STUN on the endpoint, which belongs to the anchor account: NAT diagnostics were left out.

Next steps: see [roadmap.md](roadmap.md).
