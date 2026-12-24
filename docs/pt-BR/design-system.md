# Design system

O Sonare usa os componentes e os tokens do Ardor (estilo shadcn). O que é próprio está em
`assets/css/` (`shell.css`, `ladder.css`, `flow.css` e um arquivo por página), sempre com as variáveis de cor do Ardor.

## Princípios

- **Densidade compacta** (`density='compact'`).
- **Uma ação primária por tela**: Ligar, Nova conta, Salvar. O resto é `ghost` ou `outline`.
- **Ícone com dica**: botão só de ícone sempre tem `tooltip=`.
- **Cor carrega estado, não enfeite**: verde registrado ou 2xx, amarelo tocando ou em andamento,
  vermelho 4xx a 6xx ou falha.
- **Seleção é um fundo neutro**: a linha escolhida ganha `var(--muted)`. Nunca borda ou faixa lateral
  colorida.
- **Monoespaçada para o que se copia**: URI, Call-ID, código SIP, mensagem bruta.
- **Vazio explicado**: toda lista vazia diz o que vai aparecer ali e como. A mensagem (`Empty`) fica no
  fundo da página: nunca crie um cartão só para ela. A lista de uma página de duas colunas mantém o cartão.

## Espaçamento

Uma escala só, no app inteiro (`assets/css/shell.css` sobrescreve o padrão do Ardor):

| Onde                              | Valor          |
| --------------------------------- | -------------- |
| Dentro de um cartão               | 1rem           |
| Entre os blocos de um cartão      | 0.75rem        |
| Entre cartões e colunas da página | 1rem           |
| Entre controles de um mesmo grupo | 0.5rem         |
| Linha de lista                    | 0.5rem 0.75rem |

## Classes de `assets/css/shell.css`

| Classe                     | Uso                                                                   |
| -------------------------- | --------------------------------------------------------------------- |
| `.pane-head`, `.pane-bar`  | Cabeçalho de filtros e barra de contagem de um cartão sem padding     |
| `.pane-body`               | Corpo rolável desse cartão                                            |
| `.list`, `.list.inset`     | Lista de linhas compactas; `inset` alinha o texto ao título do cartão |
| `.pair`                    | Dois controles lado a lado, com a mesma largura                       |
| `.panel`                   | Painel com borda dentro de um cartão (escada SIP)                     |
| `.call-head`, `.big-timer` | Cabeçalho da chamada e o cronômetro                                   |
| `.metrics`, `.metric`      | Faixa de métricas (codec, MOS, jitter, RTT, perda)                    |
| `.dialer`, `.fab-timer`    | Telefone flutuante e o cronômetro ao lado do botão                    |

## Moldura

Menu (Arquivo, Exibir, Chamada, Ajuda), barra lateral recolhível (Ctrl+B) com as páginas e o resumo das
contas, cabeçalho com voltar, avançar, busca (Ctrl+K), estado da engine e tema, barra de estado embaixo.
O telefone é um botão redondo no canto, com o discador num painel (Ctrl+D). A chamada que toca aparece
no topo de qualquer tela.

Abaixo de 48rem (`assets/css/narrow.css`) o menu, a barra lateral, a barra de estado e o botão redondo somem. No lugar fica
um menu embaixo, com Início, Histórico, Telefone, Contatos e Mais. O telefone cobre a página, e os formulários têm
uma coluna. O menu tem 68 px de altura, com 8 px em volta e 4 px entre os itens.

## Tema

Claro, escuro ou o do sistema; Ajustes › Aparência muda cor base, destaque, raio e escala.

## Acessibilidade

- Os componentes do Ardor trazem foco visível, papéis ARIA e navegação por teclado.
- Estado nunca é só cor: há sempre texto ao lado do ponto colorido.
