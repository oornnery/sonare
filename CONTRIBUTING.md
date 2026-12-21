# Contributing

Sonare is GPL-2.0-or-later. Contributions are licensed the same way.

## Setup

```bash
uv sync
uv run sonare
```

## Before opening a PR

```bash
uv run task check
```

The command runs formatting, lint, Markdown, types, security and tests. Fix a failing check in the code.
Never turn it off or loosen it.

## House rules

- Work goes into `dev`. `master` receives it by PR.
- A new behavior comes with its test and its docs, in the same commit.
- Docs are in English (`README.md`, `docs/`). The same change updates the Portuguese translation in
  `docs/pt-BR/`. The work log (`docs/log.md`) is English only.
- Read [docs/development.md](docs/development.md) before touching the interface. It lists the conventions and
  the Ardor pitfalls.
- The interface does not call SIP during rendering. The engine does not know about the interface. See
  [docs/architecture.md](docs/architecture.md).
- No fake data outside tests. No button without an action.
- A secret never goes into logs, exports or the repository. See [docs/security.md](docs/security.md).
