# Design system

Sonare uses the Ardor components and tokens (shadcn style). What is its own lives in
`ui/shell.css`, `diagnostics/ladder.css` and `automation/flow.css`, always with the Ardor color
variables.

## Principles

- **Compact density** (`density='compact'`): it is a work tool.
- **One primary action per screen**: Call, New account, Save. The rest is `ghost` or `outline`.
- **Icon with a tooltip**: an icon-only button always has `tooltip=`.
- **Color carries state, not decoration**: green for registered or 2xx, yellow for ringing or in
  progress, red for 4xx to 6xx or failure.
- **Selection is a neutral fill**: the chosen row gets `var(--muted)`. Never a colored border or side
  stripe.
- **Monospace for what gets copied**: URI, Call-ID, SIP code, raw message.
- **Empty state explained**: every empty list says what will appear there and how.

## Spacing

One scale for the whole app (`ui/shell.css` overrides the Ardor default):

| Where                                 | Value          |
| ------------------------------------- | -------------- |
| Inside a card                         | 1rem           |
| Between the blocks of a card          | 0.75rem        |
| Between cards and columns of the page | 1rem           |
| Between controls of the same group    | 0.5rem         |
| List row                              | 0.5rem 0.75rem |

## Classes in `ui/shell.css`

| Class                      | Use                                                                    |
| -------------------------- | ---------------------------------------------------------------------- |
| `.pane-head`, `.pane-bar`  | Filter header and count bar of a card without padding                  |
| `.pane-body`               | Scrollable body of that card                                           |
| `.list`, `.list.inset`     | List of compact rows; `inset` aligns the text with the card title      |
| `.pair`                    | Two controls side by side, with the same width                         |
| `.panel`                   | Bordered panel inside a card (SIP ladder)                              |
| `.call-head`, `.big-timer` | Call header and the timer                                              |
| `.metrics`, `.metric`      | Metrics strip (codec, MOS, jitter, RTT, loss)                          |
| `.dialer`, `.fab-timer`    | Floating phone and the timer next to the button                        |

## Frame

Menu (File, View, Call, Help), collapsible sidebar (Ctrl+B) with the pages and the account summary,
header with back, forward, search (Ctrl+K), engine status and theme, status bar at the bottom. The
phone is a round button in the corner, with the dialer in a panel (Ctrl+D). The ringing call appears
at the top of any screen.

## Theme

Light, dark or the system one; Settings › Appearance changes base color, accent, radius and scale.

## Accessibility

- The Ardor components have visible focus, ARIA roles and keyboard navigation.
- State is never only color: there is always text next to the colored dot.
- Not checked: screen reader and measured contrast.
