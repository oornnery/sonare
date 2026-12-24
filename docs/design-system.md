# Design system

Sonare uses the Ardor components and tokens (shadcn style). Its own CSS lives in `assets/css/`: `shell.css`,
`ladder.css`, `flow.css` and one file per page. Use the Ardor color variables there.

## Principles

- **Compact density** (`density='compact'`).
- **One primary action per screen**: Call, New account, Save. The rest is `ghost` or `outline`.
- **Icon with a tooltip**: an icon-only button always has `tooltip=`.
- **Color carries state, not decoration**: green for registered or 2xx, yellow for ringing or in progress,
  red for 4xx to 6xx or failure.
- **Selection is a neutral fill**: the chosen row gets `var(--muted)`. Never a colored border or side stripe.
- **Monospace for what gets copied**: URI, Call-ID, SIP code, raw message.
- **Empty states explain themselves**: every empty list says what will appear there and how. The message (`Empty`) sits on
  the page background: never add a card just to hold it. The list of a two-column page keeps its card.

## Spacing

One scale for the app. `assets/css/shell.css` overrides the Ardor default.

| Where                                 | Value          |
| ------------------------------------- | -------------- |
| Inside a card                         | 1rem           |
| Between the blocks of a card          | 0.75rem        |
| Between cards and columns of the page | 1rem           |
| Between controls of the same group    | 0.5rem         |
| List row                              | 0.5rem 0.75rem |

## Classes in `assets/css/shell.css`

| Class                      | Use                                                                   |
| -------------------------- | --------------------------------------------------------------------- |
| `.pane-head`, `.pane-bar`  | Filter header and count bar of a card, without padding                |
| `.pane-body`               | Scrollable body of that card                                          |
| `.list`, `.list.inset`     | List of compact rows. `inset` aligns the text with the card title     |
| `.pair`                    | Two controls side by side, with the same width                        |
| `.panel`                   | Bordered panel inside a card (SIP ladder)                             |
| `.call-head`, `.big-timer` | Call header and timer                                                 |
| `.metrics`, `.metric`      | Metrics strip (codec, MOS, jitter, RTT, loss)                         |
| `.dialer`, `.fab-timer`    | Floating phone, and the timer next to its button                      |

## Frame

Menu (File, View, Call, Help). Collapsible sidebar (Ctrl+B) with the pages and the account summary. Header
with back, forward, search (Ctrl+K), engine status and theme. Status bar at the bottom. The phone is a round
button in the corner, and the dialer opens in a panel (Ctrl+D). A ringing call appears at the top of any
screen.

Below 48rem (`assets/css/narrow.css`) the menu, the sidebar, the status bar and the round button hide. A bottom menu takes
their place, with Home, History, Phone, Contacts and More. The phone covers the page, and forms have one column. The menu
is 68 px high, with 8 px around it and 4 px between items.

## Theme

Light, dark, or the system's. Settings › Appearance changes base color, accent, radius and scale.

## Accessibility

- Ardor components have visible focus, ARIA roles and keyboard navigation.
- State is never shown by color alone. Colored dots always have text next to them.
