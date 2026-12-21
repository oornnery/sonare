# User flows

## First call, no account

1. Open Sonare. The engine starts on its own; the badge at the top says "Engine active".
2. Open the phone (round button in the corner, or Ctrl+D), type `1002@10.0.0.5` and call.
   "Direct (IP or URI)" is already selected.
3. The call appears in History, at the top of the list, and the timer sits next to the phone button.

## Set up an account

1. Accounts → New account. Choose the type: Registration (an extension on a PBX), By IP (a trunk with no
   registration) or Local (tests on the same machine).
2. The editor is a page with cards: General, Server, Authentication, Media, Features, Dialing and Advanced.
3. The account registers on save. The row shows the state and the reason when it fails.
4. Test sends REGISTER again and an OPTIONS: it says whether the server responds, which is not the same
   as being registered.

Transport, codecs, STUN and public address apply to all accounts: they live in Settings.

## During a call

- On the call card, in History: Mute, Hold, Keypad (DTMF), Transfer and Hang up.
- In the "…" menu: record and, with two answered calls, assisted transfer and conference.
- The ringing call has Answer and Decline at the top of any screen.

## Investigate a call that went wrong

1. History → choose the call. The Missed and Failed filters shorten the list.
2. SIP Ladder shows the exchange of messages; clicking one opens the raw text, the headers, the SDP and
   the difference from the previous one of the same type. Log lists the same messages as text; RTP Report
   shows the media.
3. In Logs, the error line carries the likely cause and "See the call".
4. In the call's "…" menu: export the ladder, the messages or the report. None of them carries credentials.

## Run a test script

1. Scripts → choose a template or start from blank.
2. Authorize the destinations the script may dial.
3. Run: the inputs are asked for, and the summary shows the result per number.

## Receive a `sip:` or `tel:` from the system

`sonare sip:1002@pbx` opens Sonare with the destination in the dialer. If a window is already open, the
destination goes to it. Sonare never dials on its own because of this.
