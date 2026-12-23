# 0002: Optional AI

- Status: draft
- Date: 2026-12-23

## Context

Sonare already runs two speech models on the computer: Piper in the Speak step and Whisper in the Listen step, both
through simple-phone and only with files the user chose. Three tasks are still done by hand:

- To know what was said in a recorded call, someone listens to all of it.
- A failed call needs someone who can read the ladder, the SDP and the RTP report.
- The note of a call is typed after it.

## Proposal

Three features, off by default. Without them Sonare works as it does today.

| Phase | Feature                                                                                  | Where it runs                                          |
| ----- | ---------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| 1     | **Transcribe** a recording: text with times, one side per channel, saved in the call     | On the computer, the Whisper model of Settings > Voice |
| 2     | **Explain this call**: what failed and what to check, from the ladder and the RTP report | A model server chosen by the user                      |
| 3     | **Write the note**: a summary of the transcript, as a draft to accept or discard         | The same server                                        |

Phase 1 needs no new dependency. Phases 2 and 3 talk to one address in Settings, in the chat format that Ollama and
llama.cpp serve on the computer itself.

Rules for every phase:

- Nothing runs by itself. Each use starts with a click.
- An address that is not on this computer asks for consent, shows the exact text that will be sent, and asks again
  for each call.
- What is sent passes through `redact` and has the digits hidden. Audio is never sent.
- Sonare downloads no model and ships with no address and no key. A key goes to the system's vault.
- A result says it came from a model. It never places a call, changes an account or edits a script.

## Alternatives

- **A model inside Sonare.** Nothing to set up, but the package grows by gigabytes and needs a new native library.
- **One cloud provider built in.** Simple for the user, but it sends call data outside and ties Sonare to a company.
- **Only `findings.py`, with more rules.** It keeps growing anyway. It explains known failures, not a transcript.

## Consequences

- The transcript is as private as the recording: deleted with the call, out of the report and the `.zip`.
- Transcribing uses the processor for minutes: it needs a progress bar, Cancel, and to wait while a call is active.
- The answers of phases 2 and 3 can be wrong, so the ladder and the numbers stay beside them.
