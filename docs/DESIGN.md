# Design system: Vitrine

Kyro shows what stands behind a pane of glass: the answer an assistant gave, the score, and how sure it is. The page is daylight; the content sits on panes in front of it. Decision D-129.

Every value lives in `apps/web/app/tokens.css`. Shared elements (buttons, fields, cards, tables, notes, tags) are in `apps/web/app/globals.css`. Each screen has its own CSS module and takes colours, corners and shadows from the tokens. `tests/tokens.test.ts` checks that the dark blocks have the same tokens and that the text pairs reach WCAG AA.

## Colour

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--color-background` | `#dcefec` | `#07222a` | The page |
| `--color-surface` | `#f7fcfb` | `#113139` | Menus, chips and fields |
| `--color-text`, `--color-muted` | deep petrol | pale mint | Words |
| `--color-button`, `--color-button-text` | deep petrol, white | mint, petrol | The main action and the current place |
| `--color-accent` | petrol | mint | Links |
| `--color-second` | burnt orange | peach | The second series and the range of a score |
| `--color-bar` | petrol | mint | Bars and the ring |
| `--color-field` | | | Borders of inputs (3:1) |
| `--color-success`, `-warning`, `-error` with `-soft` | | | States, always with a word |

`--sky-1` to `--sky-4` and `--ray` paint the daylight behind the page. It is one fixed layer and never moves.

## Materials

| Token | Use |
| --- | --- |
| `--glass` with `--blur` | The bar, the side menu, the footer and the hero panes |
| `--pane` | Every card. Almost solid, so text stays readable, and without blur, so long pages stay fast |
| `--edge` | The lit border of a pane |
| `--shadow-pane`, `--shadow-float` | Resting panes; menus and dialogs |

Blur belongs to the few layers above. Do not add it to cards.

## Type, corners, space

- One family: Mona Sans, served from the app (`--font`). Headings use weight `--weight-head` and tracking `--track-head`. No uppercase labels and no wide letter-spacing.
- Corners: `--radius-l` for panes, `--radius-m` for inner blocks, `--radius-s` for buttons, fields and chips.
- 16 px between panes. 120 px between sections of the landing page, 84 px on a phone.
- Text and controls start at the same left edge. Headings of sections are not centred.

## Icons

One set in `components/icon.tsx`: 24 px grid, 1.8 stroke, the colour of the text. No emoji. A word always stands beside the icon, or a hidden label says what it is.

## Motion

| What | How | Why |
| --- | --- | --- |
| Button press and hover | `--fast` (140 ms), `--ease` | Feedback |
| Hero panes | Arrive once, 900 ms, 140 and 240 ms apart; turn a few degrees towards the pointer | The one signature moment |
| Walk-through window | Lies back and rises flat as it is scrolled to; its four steps move on their own and have a pause button | Explains the product |
| Plan under the pointer | 260 ms lift | Shows which plan is in hand |

Only `transform` and `opacity` move. Keyboard actions and data do not animate. With `prefers-reduced-motion` nothing moves by itself. Touch screens get no tilt.

## Layout

- Landing: words beside the stage of panes, the walk-through, questions, plans, guides, questions and answers, about.
- App: a floating side menu from 801 px, a menu button below that.
- Dashboard: twelve columns from 901 px, one below. The score comes first and largest, then the engines and what changed, then Google figures, readiness and share of voice, then the graphs.

## States

Loading shows the frame with blocks in the shape of the page. A page whose data did not arrive says so and offers "Try again". Empty and locked states say what is missing and which plan has it. Paper is always light.
