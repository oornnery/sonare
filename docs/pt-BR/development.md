# Desenvolvimento

```bash
uv sync
uv run sonare            # abre a janela
uv run task check        # ruff, rumdl, ty, bandit, pip-audit, pytest
uv run task fmt
```

## Como o código se organiza

Um pacote por área, com o seu estado e as suas telas:

| Pacote               | Estado (`state.py`)              | Telas (`views.py`)              |
| -------------------- | -------------------------------- | ------------------------------- |
| `sonare/contacts/`   | `ContactsState`, `MessagesState` | `contacts`                      |
| `sonare/accounts/`   | `AccountsMixin` (em `Sonare`)    | lista e editor de conta         |
| `sonare/settings/`   | `SettingsState` (`s.prefs`)      | Ajustes por seção               |
| `sonare/automation/` | `AutomationState`                | `automation`                    |
| `sonare/logs/`       | `LogsState`                      | `logs`                          |
| `sonare/tools/`      | `ToolsState`                     | `tools`                         |
| `sonare/desk/`       | `DeskState`                      | `ui/home.py`, `ui/history.py`   |
| `sonare/` (raiz)     | `state.Sonare`                   | `ui/views.py`, `ui/messages.py` |

Núcleo compartilhado: `telephony/` (modelos, engine, plano de discagem), `storage.py`,
`vault.py`, `journal.py`, `runtime.py`, `actions.py`.

## Regras de uma área

- O estado da área é um `ardor.State` que mora num campo de `Sonare` (`s.contacts`, `s.tools`...). Os
  handlers são métodos dessa classe: `Button(on_click=ContactsState.add)`. O Ardor acha o sub-estado pela
  classe.
- `boot(self)` roda uma vez ao abrir. `on_event(self, event)` recebe cada evento da engine
  (`telephony/models.py`, tipo `Event`). Os dois já rodam dentro de um handler: pode atribuir em `self` e
  chamar `toast()`.
- Um sub-estado não enxerga o estado raiz. O que precisar de fora vem de `sonare.runtime.rt()`:
  `rt().store` (SQLite; `rt().store.db` é a conexão), `rt().engine` (comandos), `rt().journal`
  (sinalização, RTP e logs na memória), `rt().vault`. Para discar: `sonare.actions.dial(texto)`, que levanta
  `ValueError` com a mensagem para o usuário.
- A tela recebe o estado raiz: `def contacts(s: Sonare)`, e lê `s.contacts`. Importe `Sonare` só sob
  `TYPE_CHECKING`.
- Tabelas próprias: a área cria com `CREATE TABLE IF NOT EXISTS` no seu `boot`, num módulo seu. Consultas
  sempre com parâmetros e SQL literal (o bandit recusa SQL montado por f-string ou concatenação).
- Nada de SIP nem de disco durante a renderização. A tela só lê o estado.
- Comandos da engine voltam na hora; o resultado chega depois como evento em `on_event`.
- Dado ausente aparece como "—" (`sonare.fmt.measured`), nunca como zero.
- Nenhum botão sem ação, nenhum dado fictício. O que não der para fazer fica fora da tela e entra em
  `docs/feature-matrix.md` como "falta" ou "bloqueado".

## Idiomas

O texto no código é o inglês; logs, erros técnicos e comentários também. `from sonare.i18n import t`:

```python
Button(t('New account'))
Text(t('{n} calls', n=len(records)))
Stat(t('Missed', ctx='plural'), n)  # mesmo inglês, outra tradução
```

- Marque com `t()` tudo o que o usuário lê; não marque `key=`, ícones, classes nem texto técnico SIP.
- A tradução fica em `src/sonare/locale/<código>/*.json`, um objeto `{"texto em inglês": "tradução"}`
  com os mesmos `{campos}`. O que faltar aparece em inglês. Com `ctx=`, a chave é `contexto|texto`.
- `tests/test_i18n.py` falha se um texto marcado não tem tradução, se sobra chave no catálogo ou se os
  campos não batem.
- Para acrescentar um idioma: crie `locale/<código>/`, copie os JSON de `locale/pt-BR/`, traduza os valores
  e ponha o nome em `i18n.NAMES`.
- Logs, mensagens de erro técnico e nomes de comando da engine não passam por `t()`: ficam em inglês.
- O idioma vem do que Ajustes › Geral gravou, de `SONARE_LANG` ou do sistema, nessa ordem, e vale desde a abertura.
  Sem nenhum deles (ou com o sistema em outro idioma que não o português), vale o inglês. Os testes fixam `pt-BR`.
- Desde o Ardor 0.0.32 todo texto embutido nele é inglês. O que o usuário vê e o Ardor deixa trocar passa por
  `t()`: `Appearance(labels=)` (`LOOK_LABELS`), `label=` do `Menubar`, `no=`/`cancel=` de `confirm` e `prompt`,
  `submit_label=` da paleta, `aria_label=` do `Switch`. Falta o que o Ardor não deixa trocar.

## Ardor: o que não é óbvio

- O estado é um dataclass congelado; listas são tuplas de dataclasses congeladas. `Field` é o texto de um
  `Input`: `Input(s.contacts.name)`; para limpar, `self.name = Field()`.
- `Switch(ContactsState.favorite)` e `Select(ContactsState.kind, opções)` ligam direto num campo da classe.
- `on_click=Handler, value=x` chama `handler(self, x)`; `on_change` chama `handler(self, valor)`.
- `Button` não aceita filhos: só `text` e `icon`. Botão só com ícone leva `tooltip=`.
- Props de layout: `gap`, `pad`, `grow`, `width`, `height`, `align`, `justify`. Não existe `max_width`.
- Dê `key=` estável a tudo o que se repete numa lista e ao que os testes clicam.
- Sub-view (função geradora) não vai como argumento de um componente: use o bloco
  `with Card(): yield sub_view(s)`.
- Em `Html(t"...")`, `{{` é chave literal: um dicionário de estilo se escreve `style={ {'left': x} }`.
- Efeitos só dentro de handler: `toast`, `confirm`, `prompt`, `open_file`, `save_file`, `copy`, `every`,
  `navigate`.
- As assinaturas estão em `.venv/lib/python3.15/site-packages/ardor/` (README do projeto:
  <https://github.com/oornnery/ardor>). O pacote no PyPI é `pyardor` (`import ardor`); a versão vai fixada em
  `pyproject.toml`. Ícones: nomes do Lucide; um nome errado dá erro com sugestões.
- Itens de menu e da paleta levam `key=` (`item('new-contact', ...)` em `ui/commands.py`): o evento é
  `item:<chave>`, não a posição. Os testes acham o item pelo texto e mandam `item["i"]`.
- A paleta liga para o que se digita: `CommandPalette(on_submit=Sonare.dial_typed, submit_label=...)`. A linha só
  aparece quando nenhum comando casa com o texto.
- Painéis lado a lado são `Resizable(stack_below=...)` (`desk/panes.py`): mais estreito que isso o Ardor empilha
  os painéis, tira o divisor e põe a classe `stacked`, que o CSS de cada página usa. A largura é a da área da
  página, não a da janela. O telefone fixo é um `SidePanel`; a largura fica em `dock_width` e no banco.
- Abrir uma pasta no sistema: `sonare.folder.open_folder` (cria a pasta antes; `open_path` exige que exista).
  `focus_window()` traz a janela para a frente; escondida na bandeja ela precisa de `window('show')` antes
  (`Sonare._raise`).
- Fechar para a bandeja: `App(on_close=Sonare.shutdown)` chama `keep_open()` e `window('hide')` quando
  `DeskState.hides_on_close()` (opção ligada e `Tray.running`); `quit_app()` ignora o `keep_open()`. O
  `Tester` testa com `try_close()` (devolve `False` se o app ficou aberto).
- Gravação no player: `media_url(arquivo)` dentro de um `<audio>` (`ui/player.py`). `App(media=...)` é fixo ao
  montar (`app.media_folders`: a pasta padrão e a de Ajustes), então uma pasta trocada depois só toca ao
  reabrir. Em `--web` não há `Range`; na janela nativa a URL é `file://`.
- `NavItem(badge=)` mostra as não lidas no item Mensagens (`views.unread`); `ChatMessage(markdown=False)`
  mostra o corpo do SIP MESSAGE como texto puro; `Text(truncate=True)` e a descrição do `Item` mostram o texto
  inteiro no hover, então as prévias só são cortadas a 400 caracteres (`PREVIEW`).
- Textos fixos no JavaScript do Ardor não passam por `t()`: o rodapé da paleta ("move", "open", "close"),
  "No results", o `aria-label` da alça do `SidePanel` e do botão de copiar do `Code`, e os nomes das cores base
  do painel Aparência. Ficam em inglês em qualquer idioma até o Ardor aceitá-los como props.

## Testes

`tests/conftest.py` dá a fixture `desk`: a aplicação montada sem janela (`desk.ui` é o `Tester` do Ardor),
com banco em memória e uma engine falsa. `desk.engine.commands` guarda os comandos pedidos;
`desk.emit(evento, ...)` entrega eventos como a engine faria. Veja `tests/test_app.py`.

- `desk.ui.navigate('contacts')`, `desk.ui.click(key_ou_texto)`, `desk.ui.type(key, texto)`,
  `desk.ui.change(key, valor)`, `desk.ui.texts()`, `desk.ui.toasts`, `desk.ui.answer('yes')`.
- Nome do teste diz o comportamento: `test_ended_call_survives_in_the_history`.
- Lógica pura (parsers, regras) ganha teste de unidade sem a interface.

Um teste headless não garante o visual. Antes de dar uma tela por pronta, abra a janela:
`uv run python -m sonare --screenshot /caminho/tela.png --size 1440x900` (Linux com Qt).

`uv run python tests/shots.py` refaz as imagens do README, com dados inventados.
