# Contribuindo

O Sonare é GPL-2.0-or-later. Ao contribuir, você concorda em licenciar a contribuição assim.

## Preparar

```bash
uv sync
```

```bash
uv run sonare
```

## Antes de abrir um PR

```bash
uv run task check
```

O comando roda formatação, lint, Markdown, tipos, segurança e testes. Uma checagem que falha se
corrige no código: não a desligue nem a afrouxe.

## Regras da casa

- O trabalho entra em `dev`; `master` recebe por PR.
- Um comportamento novo vem com o seu teste e com a documentação, no mesmo commit.
- A documentação é escrita em inglês (`README.md`, `docs/`); a mesma mudança atualiza a tradução em
  `docs/pt-BR/`. O registro de trabalho (`docs/log.md`) existe só em inglês.
- Leia [docs/development.md](development.md) antes de mexer na interface: ele lista as
  convenções e as pegadinhas do Ardor.
- A interface não chama SIP durante a renderização, e a engine não conhece a interface. Veja
  [docs/architecture.md](architecture.md).
- Nada de dado fictício fora de teste, nem botão sem ação.
- Segredo nunca vai para log, exportação ou repositório. Veja [docs/security.md](security.md).
