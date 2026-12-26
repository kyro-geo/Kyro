# Design system: the board

Kyro asks a set of questions to a set of engines. That is a board: rows are questions, columns are engines, and a block stands where the answer names the business. The landing page shows a sample board, the dashboard shows the real one. The page is daylight; the content sits on panes in front of it. Decision D-130.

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
| `--color-bar` | petrol | mint | Bars |
| `--color-rival` | teal | teal | Competitors in Share of Voice |
| `--color-tile`, `--color-tile-side` | deep petrol | mint | A block: the answer names the business |
| `--color-slab`, `--color-slot` | teal, pale teal | | The board and its empty places |
| `--color-range` | peach | rust | The confidence band on the scale |
| `--color-deep` with `-text`, `-muted`, `-line` | | | The dark panels: the plan Pro, the closing block, the footer |
| `--color-field` | | | Borders of inputs (3:1) |
| `--color-success`, `-warning`, `-error` with `-soft` | | | States, always with a word |

`--sky-1` to `--sky-4` and `--ray` paint the daylight behind the page. It is one fixed layer and never moves.

## Materials

| Token | Use |
| --- | --- |
| `--glass` | The side menu |
| `--blur` | The card of the sign-in pages |
| `--pane` | Every card. Almost solid, so text stays readable, and without blur, so long pages stay fast |
| `--edge` | The lit border of a pane |
| `--shadow-pane`, `--shadow-float` | Resting panes; menus and dialogs |

Blur belongs to that one card. Do not add it to other cards.

## Type, corners, space

- One family: Archivo, served from the app (`--font`). Body text is 16 px. Headings use weight `--weight-head`, width `--stretch-head` and tracking `--track-head`. No uppercase labels and no wide letter-spacing.
- Corners: `--radius-l` for panes, `--radius-m` for inner blocks, `--radius-s` for buttons, fields and chips.
- 16 px between panes. Sections of the landing page stand well apart, less on a phone.
- Text and controls start at the same left edge. Headings of sections are not centred.

## Icons

One set in `components/icon.tsx`: 24 px grid, 1.8 stroke, the colour of the text. No emoji. A word always stands beside the icon, or a hidden label says what it is.

## Motion

| What | How | Why |
| --- | --- | --- |
| Button press and hover | `--fast` (140 ms), `--ease` | Feedback |
| Hero board | The blocks rise once, then the board leans a few degrees towards the pointer; the place under the pointer turns yellow | The one signature moment |
| Walk-through | Four tabs; the tile turns over to the next step. It moves on its own and has a pause button | Explains the product |
| Sample question | Pointing at it or pressing it fills in its row | Shows how a score is made |

Only `transform` and `opacity` move; the hero board is drawn on a canvas at the sharpness of the screen, so it never blurs. Keyboard actions and data do not animate. With `prefers-reduced-motion` nothing moves by itself. Touch screens get no tilt.

## Layout

- Landing: the board beside the words, the walk-through, the sample questions, plans, guides, questions and answers, about. The bar floats and is at most 1060 px wide.
- Plans: one table from 981 px, a list of cards below that.
- App: a side menu of 236 px from 981 px that folds to 72 px (`lib/menu.ts`; the browser remembers it), a menu button below that.
- Dashboard: twelve columns from 901 px, one below. The score and what to fix first stand beside "Where you are named", then the engines and what changed, then Google figures, readiness and share of voice, then the graphs.

## States

Loading shows the frame with blocks in the shape of the page. A page whose data did not arrive says so and offers "Try again". Empty and locked states say what is missing and which plan has it. Paper is always light.
