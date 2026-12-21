# Contributing

Sonare is GPL-2.0-or-later. By contributing, you agree to license your contribution the same way.

## Setup

```bash
uv sync
```

```bash
uv run sonare
```

## Before opening a PR

```bash
uv run task check
```

The command runs formatting, lint, Markdown, types, security and tests. A check that fails is fixed in
the code: do not turn it off or loosen it.

## House rules

- Work goes into `dev`; `master` receives it by PR.
- A new behavior comes with its test and its documentation, in the same commit.
- Docs are written in English (`README.md`, `docs/`); the same change updates the Portuguese
  translation in `docs/pt-BR/`. The work log (`docs/log.md`) is English only.
- Read [docs/development.md](docs/development.md) before touching the interface: it lists the conventions
  and the pitfalls of Ardor.
- The interface does not call SIP during rendering, and the engine does not know about the interface. See
  [docs/architecture.md](docs/architecture.md).
- No fake data outside tests, and no button without an action.
- A secret never goes into logs, exports or the repository. See [docs/security.md](docs/security.md).
