# Specification

What Sonare is, who it is for, and what it is not. The state of each item is in the
[feature matrix](feature-matrix.md).

## Product

An open-source desktop SIP softphone for two audiences in one window:

- **Those who only want to make calls**: accounts, phone, history, contacts, messages.
- **Those who operate telephony** (support, development, testing): signaling, media, logs, tools and test
  scripts.

Both use the same screens. Call signaling appears in History itself.

## Constraints

- Python 3.14+, uv, Ruff, ty, pytest, SQLite, asyncio.
- Interface in Ardor. SIP engine in simple-phone, through its public API only.
- No HTTP server, no required external service, no telemetry.
- One process (modular monolith), with the interface separate from SIP.

## Behavior requirements

- No SIP call happens during rendering.
- Call and registration events are never dropped. High-frequency statistics may be grouped.
- An unmeasured value shows as "—", never zero.
- What the engine or the platform does not do stays off the screen. The matrix says why.
- A destructive action asks for confirmation.
- An imported file is validated before it comes in.

## Out of scope for this version

- Video.
- PCAP capture. Signaling comes from the engine's events, not from the network.
- AI features (transcription, synthesis, assistant).
