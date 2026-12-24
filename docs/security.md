# Security and privacy

## Credentials

- Account passwords go to the system keyring, never to SQLite.
- "Save password" off, or no keyring: the password lasts until Sonare closes. Turning the option off on an
  account with a saved password removes it from the keyring.
- Duplicating an account and exporting accounts as JSON never carry passwords.
- The configuration `.zip` leaves out passwords, secret values and the recording folder, unless "Take the passwords
  along" is on in the export. Then they go in `secrets.enc`, encrypted (Fernet: AES-128-CBC with HMAC-SHA256) with a key
  made from a passphrase of at least 12 characters (scrypt, 128 MB). Nothing recovers a lost passphrase.
- `secrets.enc` opens only with the other files of the `.zip` exactly as exported, so nobody can swap a server and get
  the password sent there. An import fills in only the passwords this machine does not have.
- A password written as `${NAME}` is a reference, not a secret. The secret stays in the keyring, as the
  variable's value. A stored password that is exactly one `${NAME}` is replaced by that value when the
  account opens. Imports use this for passwords turned into `${LABEL_PASSWORD}`.
- SIP messages lose their secrets in the engine, before they reach the session journal or SQLite.

## What goes into files

SIP messages, call reports and logs pass through `simple_phone.redact`. It writes `<removed>` in place of the
answer to the authentication challenge (Digest `response` and `cnonce`, Basic, Bearer), a password in a URI
(`sip:user:password@host`), the SRTP keys and the ICE password. Copies and the Logs lines on screen get the
same treatment.

A report still contains user names, numbers, IP addresses and Call-IDs, and the DTMF digits unless "Hide the digits
typed in the call" is on (Settings > Recording). Check it before sharing.

## Network

- No telemetry. No required external service.
- The new-version check ("Check for a new version", off by default, and "Check now", both in Settings ›
  General) is the only network use besides SIP. It sends a GET to the public GitHub API with no user data, and
  only the version number is read. The link in the notice is built by Sonare.
- Besides that, Sonare talks only to the accounts' SIP servers, the dialed destinations, the tools the user
  runs (DNS, OPTIONS, port test), and the webhooks the user registered.
- Webhooks: `http` and `https` only, to registered URLs. The body is signed with HMAC-SHA256. The secret is a
  variable kept in the keyring, never in the database. Webhooks are turned off on import.
- SIP ports listen on all interfaces by default. Settings › Network and NAT › Interface restricts them.
- Automatic recording is off. Recordings stay on the computer.
- The default transport is UDP, with no encryption on signaling or media. TLS is chosen in Settings › Network
  and NAT and applies to all accounts. The server certificate is checked against the system's, and a
  self-signed one is refused. SRTP is set per account; the mandatory mode requires TLS.

## Input from outside

- Imported files have a size limit and are validated field by field. JSON nested too deeply is refused. An
  imported account comes in off, without automatic answer. The import warns when the account has a proxy.
- The general import (Settings) reads the `.zip` without extracting anything to disk. It refuses an absolute
  path, `..`, a backslash, a repeated name, a file over 4 MB (measured while decompressing, not from the
  header), more than 16 MB in total, an unknown format version, and invalid TOML.
- Accounts, contacts, scripts and preferences go through the same validators as the screens.
- Nothing gains power on import. New items come in off. An existing account, webhook or script whose
  destination changed is turned off, so a password or event never goes to a new place unseen. Before writing,
  Sonare keeps a copy of the current configuration and rehearses the write on a copy of the database.
- Network input has limits: 5000 calls in the history (the oldest leave, with their recording), 500 messages
  per contact, and 20,000 messages in total. Call and message notices are rate-limited.
- `sonare sip:...` and the single-instance socket (127.0.0.1 only) fill in the dialer and never dial. The
  socket needs a secret kept in a file with 0600 permission in the data folder.
- Deleting from the history asks for confirmation. It removes the recording only if the recording is in the
  recordings folder.
- SQL is always literal and parameterized.

## Scripts

- They dial only destinations the user has authorized. User and host are compared separately. `*` does not
  cross `@`. A destination with `;`, `?` or more than one `@` is refused.
- One run at a time, with a ceiling on calls and duration.
- Values with `${variable}` are validated again after they are resolved.
- Speak and Listen use only the voice and model chosen in Settings. Piper gets the path to the `.onnx` (never a
  name, which would make it download). Whisper opens with `local_files_only`. Audio and heard text stay on the
  computer, and the text appears only in the run log.
- An audio file enters only through the file picker. An imported script loses its paths and never comes in
  active or pinned.

## Code signing policy

- The Windows builds are not signed yet. They come from the `publish` workflow, built from the tag.
- Committers, reviewers and approvers: [oornnery](https://github.com/oornnery).
- Sonare sends no information to other systems unless the user asks for it. See [Network](#network).

## Reporting a problem

Open an issue without exploitable details. Ask for a private channel.
