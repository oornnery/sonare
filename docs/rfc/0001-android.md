# 0001: Sonare on Android

- Status: accepted
- Date: 2026-12-23

## Context

simple-phone has Android wheels: arm64_v8a and x86_64, API 24 or later, Python 3.13 to 3.15, with the same API as
on the desktop. Ardor needs Python 3.14, so 3.14 and 3.15 are the ones that serve. The window is what is missing: Ardor draws in Qt or in the WebView of Windows and macOS.

Sonare 0.0.32 in a 390×844 window:

- With the sidebar open, the content gets about 150 px and is cut. The menu bar and the status bar take two more
  rows.
- With those three hidden, Home, History, Accounts and Settings fit in one column. What still breaks: the top
  bar and the Scripts buttons run off the edge, the Home period buttons and the account rows crowd, the search
  of Variables covers its filter, and the phone button covers the last row.

## Proposal

One code base and one package. The phone gets the same pages in one column, not a second interface.

| Piece                                                                                | Who                       |
| ------------------------------------------------------------------------------------ | ------------------------- |
| Window in the system WebView, app packaging                                          | Ardor                     |
| Narrow `AppShell`: the sidebar as a drawer, no status bar, a menu bar that scrolls   | Ardor, planned for 0.0.50 |
| Back button, pause and resume, permissions, data folder, file picker, keyboard       | Ardor                     |
| SIP, media, audio                                                                    | simple-phone              |
| Main menu at the bottom: Home, History, Phone, Contacts, More (profile, other pages) | Sonare                    |
| Pages in one column, the phone in full screen, touch targets                         | Sonare                    |
| Dependencies by platform; no tray, global shortcuts or second-instance check         | Sonare                    |
| Bridge to the Android Keystore                                                       | Ardor                     |
| Which passwords to keep in it, and when to ask                                       | Sonare                    |

Phases, each one useful by itself:

1. **Narrow window.** Sonare works at 390 px wide, on the desktop too.
2. **First APK.** Opens on the emulator, registers an account and makes a call with the app open.
3. **Real phone.** Microphone permission, passwords in the Keystore, a call where both sides hear each other.

Out of this RFC: calls with the app closed, the choice of speaker or Bluetooth, and echo cancellation. They wait
for simple-phone.

## Alternatives

- **A native app in Kotlin.** Better system integration, but a second interface to write and keep.
- **`sonare --web` opened in the phone's browser.** Works on a narrow window sooner, but the call and its audio
  stay on the computer.

## Consequences

- Every page has two widths to look at before a release.
- The packaging tool is a new dependency and needs a choice before phase 2. Ardor proposes Briefcase, with its
  local server shown in a `toga.WebView`, after a short trial that measures start time, time per click and size.
- Until the Keystore piece exists, passwords on Android last only while the app is open. They are never written
  to a plain file.
- Speak and Listen, and the global shortcuts, stay on the desktop.
