# ADR 0004: GPL-2.0-or-later license

## Context

simple-phone is GPL-2.0-or-later because it embeds PJSIP. Sonare imports it and is distributed with it.

## Decision

Sonare is GPL-2.0-or-later.

## Consequences

- Whoever distributes Sonare distributes the source code under the same terms.
- Dependencies with a license incompatible with the GPL do not come in.
