# Security and privacy

## Credentials

- An account's password goes to the system keyring. It never goes into SQLite.
- "Save password" off, or keyring unavailable: the password lasts only until Sonare closes. Turning the
  option off on an account that already had a saved password removes it from the keyring and keeps it
  only in the session.
- Duplicating, exporting and importing accounts does not carry passwords. The configuration .zip
  (`config.toml`, `contacts.toml`, `scripts/`) does not carry passwords, secret values or the recording
  folder either; the export says how many secrets stayed in the keyring. Encrypting passwords in the
  file requires an authenticated cipher, which the standard library does not have: that is why there is
  no "export with passphrase".
- The SIP authentication response (`Authorization`, `Proxy-Authorization`) is hidden in the engine,
  before the message reaches the session journal and SQLite.

## What goes into files

The ladder, SIP messages, call report and logs pass through `diagnostics.export.sanitize`: the headers
`Authorization`, `Proxy-Authorization`, `WWW-Authenticate` and `Proxy-Authenticate` become `[hidden]`,
including when they are folded across several lines, and a password embedded in a URI
(`sip:user:password@host`) too. The same applies to what is copied and to the Logs lines on screen.

A report still contains numbers, IP addresses and Call-IDs. Check it before sharing.

## Network

- No telemetry. No mandatory external service.
- "Check for a new version" (Settings › General) is the only contact Sonare makes on its own with an
  external service, and it is off by default: a GET to the public GitHub API, with no user data. From the
  response only the version number is used; the link the notice opens is built by Sonare.
- Sonare only talks to the accounts' SIP servers, to the dialed destinations, to what the user asks for
  in the tools (DNS, OPTIONS, port test) and to the webhooks the user registered.
- Webhooks: only `http` and `https`, only to registered URLs, body signed with HMAC-SHA256. The secret is
  always a variable kept in the keyring, never text in the database. They come off when imported.
- The SIP ports listen on all interfaces by default; Settings › Network and NAT › Interface restricts it.
- Automatic recording starts off. Recordings stay only on the computer.
- The default is UDP, with no encryption on signaling or media. TLS is chosen in Settings › Network and
  NAT and applies to all accounts; the server certificate is checked against the system's, and a
  self-signed one is refused. SRTP is turned on per account; the mandatory mode requires TLS.

## Input from outside

- An imported file (accounts, contacts, scripts, configuration) has a size limit and is validated field
  by field; JSON nested too deeply is refused. An imported account comes in off, without automatic
  answer, and the message warns when it carries a proxy.
- The general import (Settings) reads the `.zip` without extracting anything to disk and refuses an
  absolute path, `..`, a backslash, a repeated name, a file over 4 MB (measured when decompressing, not
  by the header), more than 16 MB in total, an unknown format version and invalid TOML. Accounts,
  contacts, scripts and preferences go through the same validators as the screens. Nothing that arrives
  gains power: a new item comes in off, and an account, webhook or script that already existed and has
  changed destination is turned off, so that a password or an event does not go to another place without
  the user seeing it. Before writing, there is a copy of the current configuration and a rehearsal on a
  copy of the database.
- What arrives from the network has a ceiling: 5000 calls in the history (the oldest leave, with their
  recording), 500 messages per contact and 20,000 in total. Call and message notices are rate-limited.
- `sonare sip:...` and the single-instance socket (127.0.0.1 only) fill in the dialer and never dial.
  The socket requires a secret kept in a file with 0600 permission in the data folder.
- Deleting from the history asks for confirmation and removes the recording, only if it is in the
  recordings folder.
- SQL is always literal and parameterized.

## Scripts

- They only dial destinations the user has authorized. User and host are compared separately, `*` does
  not cross the `@`, and a destination with `;`, `?` or more than one `@` is refused.
- One run at a time, with a ceiling on calls and duration.
- Values with `${variable}` are validated again after they are resolved.
- Speak and Listen run only with the voice and the model the user chose in Settings: Piper receives the
  path to the `.onnx` (never a name, which it would download) and Whisper opens with `local_files_only`.
  The audio and the heard text stay on the computer, and the text only appears in the run log.
- An audio file only enters through the file picker; an imported script loses its paths and never comes
  in active or pinned.

## Reporting a problem

Open an issue without exploitable details and ask for a private channel.
