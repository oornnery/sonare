# ADR 0002: a local anchor account owns the endpoint

## Context

In simple-phone, the first `AsyncPhone` opened owns the PJSIP endpoint. If it were a user account,
deleting or turning off that account would drop the others. And a direct call by IP or URI needs some
account.

## Decision

The engine first opens a local account with no registration (`direct`). It owns the endpoint and serves
direct calls. The user's accounts are opened afterwards, with `auto_register=False`, and then registered:
an account whose registration fails stays open and can try again.

## Consequences

- Accounts come and go without affecting the others.
- Sonare calls without any account configured.
- The local SIP port (5070) belongs to the anchor; if it is busy, the engine asks for a free port.
