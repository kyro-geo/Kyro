# Redesign: findings and themes

Branch `redesign/ui`. Gauge keeps the original layout; the three other themes each show their own (D-123, D-128). Previews: `/theme-preview` (temporary).

## 1. Findings on the app before the redesign

> DEGRADED: single-context. One reviewer did the design review and the detector run, so the two are not independent.
> Questions skipped: none were asked; the brief already gave the answers.

**Checked:** 78 screenshots at 1440 and 390 px in the local stack with made-up accounts, the Impeccable detector, and a contrast and heading check on 18 page and mode combinations.

**Not reached:** `/login/code`, setup steps 5 and 6, the Google and GitHub sign-in buttons, an open checkout, invoices, a connected GitHub repository, Page Builder on a plan that has it, and the Accuracy Check tab.

### Scores (a judgement, not a measurement)

| Usability heuristic       | 0 to 4       | Why                                                                  |
| ------------------------- | ------------ | -------------------------------------------------------------------- |
| Visibility of status      | 3            | Dates and sources are everywhere; there are no loading states        |
| Match with the real world | 3            | Plain words; "index" and "band" need their notes                     |
| User control              | 3            | Back on every setup step                                             |
| Consistency               | 2            | Emoji, text symbols and drawn icons are mixed; about 19 corner sizes |
| Error prevention          | 3            | Costs are shown before generating                                    |
| Recognition over recall   | 3            | Labels on all navigation                                             |
| Flexibility               | 2            | Tables search and sort; there are few shortcuts                      |
| Minimalist design         | 1            | The dashboard has about 14 cards of equal weight                     |
| Error recovery            | 2            | Good messages, but no error page inside the app                      |
| Help                      | 3            | Notes beside the numbers                                             |
| **Total**                 | **25 of 40** |                                                                      |

| Technical audit  | 0 to 4       | Why                                                                                 |
| ---------------- | ------------ | ----------------------------------------------------------------------------------- |
| Accessibility    | 3            | One contrast failure, in the band that is now removed; heavy use of very small text |
| Performance      | 3            | No layout library and small pages; not profiled                                     |
| Theming          | 2            | Tokens exist, but about 66 colours are written directly in 11 files                 |
| Responsive       | 3            | No sideways scroll; two tables read badly on phones                                 |
| Generic patterns | 1            | See the list below                                                                  |
| **Total**        | **12 of 20** |                                                                                     |

### The ten worst problems

1. The look belongs to no product: Inter, indigo `#3a3fcf`, near-black navy and cream (`app/tokens.css`, `app/globals.css`).
2. The dashboard gives every card the same weight. It is 3,820 px tall at 1440 and 5,837 px at 390 (`app/dashboard/view.tsx`, `dashboard.module.css`).
3. The score is a large number while its 95% band is small grey text (`app/dashboard/view.tsx`).
4. Icons mix emoji, text symbols and drawings (`components/shell.tsx`, `components/locks.tsx`, `components/brand-switcher.tsx`).
5. Text is too small: 248 pieces of text of 13 px or less on the dashboard, 145 on AI Queries, 90 on Competitors.
6. About 66 colours, 28 font sizes and 19 corner sizes sit outside the tokens (`landing.module.css`, `public.module.css`, `shell.module.css`, `(auth)/auth-form.tsx`).
7. There is no `loading.tsx` or `error.tsx`, and `app/not-found.tsx` uses inline styles.
8. Buttons do not react to a press, and state changes are sudden (`app/globals.css`).
9. On a phone, the AI Queries table leaves gaps and the Off-Site table shows one word on each line (`app/queries`, `app/offsite`).
10. Login is a small card on an empty page, and the add-ons card in pricing is half empty (`(auth)/auth-form.tsx`, `(public)/pricing-section.tsx`).

### Generic "AI-made" patterns

- Inter as the only typeface (`app/globals.css`).
- Indigo accent on cream and navy (`app/tokens.css`).
- A small label or pill above headings (`(public)/page.tsx`, `pricing/page.tsx`, `blog/page.tsx`, `pricing-section.tsx`).
- Overlapping icon bubbles and a highlighted phrase in the headline (`(public)/page.tsx`, `landing.module.css`).
- Imitation browser window dots and a walk-through that moves by itself (`(public)/demo.tsx`).
- A full-width accent band before the footer (`(public)/page.tsx`; removed).
- Three equal blog cards with abstract circles (`(public)/blog/cards.tsx`).
- Cards inside cards (Improve Pages, dashboard notes).
- Emoji used as icons (`components/shell.tsx`, `components/locks.tsx`).
- A coloured stripe on one side of a box (`app/blog-writer/blog.module.css`).
- Text arrows after links (`(public)/blog/cards.tsx`).

Some of these are part of the layout that stays. The theme can restyle them but not remove them.

**What is good and stays:** honest wording, bands, sources and dates, labelled charts with "Show as table", real HTML controls, and locks that name the plan.

## 2. The four themes

Second round. The owner kept Gauge from the first round and asked for three new themes with different design languages, their own layouts, light 3D, glass and soft relief. Roll Call, Blue Pencil and Signboard were dropped. Pages, features, facts and words are the same in all four, and every theme has a light and a dark mode.

|                   | Gauge                                              | Atlas                                                              | Vitrine                                                             | Porcelain                                                              |
| ----------------- | -------------------------------------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| Design language   | Swiss modernism                                    | Editorial, with 3D                                                 | Glass, with a bento grid                                            | Soft relief (neumorphism) with real controls                           |
| Main mode         | Light                                              | Dark                                                               | Light                                                               | Light                                                                  |
| Ground, accent    | `#eef1f0`, `#c4360a`                               | `#16090d`, `#ffb3bf`                                               | `#dcefec`, `#005a66`                                                | `#e8eaef`, `#1b3fb8`                                                   |
| Type              | Archivo, wide; Martian Mono                        | Hedvig Letters Serif; Instrument Sans                              | Mona Sans                                                           | Wix Madefor Display                                                    |
| Landing layout    | The original                                       | Tall opening screen; questions as a ledger; plans as rows          | Words beside a stage of panes; four steps as a mosaic               | The first screen is a device whose keys choose the questions           |
| Dashboard layout  | The original                                       | Menu along the top; score, then fixes, then questions; no cards    | Floating menu; score beside engines and results                     | Menu as a keypad; score, engines and first fixes side by side          |
| 3D                | A field of marks that settles into a peak (canvas) | A globe set in customers' questions, with one name lit (canvas)    | Panes at three depths that lean to the pointer (CSS)                | A leaning console, a knob that points at the choice, a switch (CSS)    |
| Strength          | Shows honest measurement best                      | The strongest first impression; the idea is clear without a word   | Friendly and modern; shows the product at once                      | The visitor uses the product in the first screen                       |
| Risk              | Can feel cold                                      | Rows without cards need care on the dense app pages                | Glass is a common style; it needs the daylight behind it            | Soft edges are weak by nature, so every state also needs a second sign |

**Recommendation: Atlas.** Its picture says what Kyro does: customers' questions, and one name among them.

**Third round.** The owner prefers Vitrine and asked to see it on the original layout too. `/theme-preview/compare` shows both side by side at a real screen width; scrolling one scrolls the other. On the original layout the glass is in the bar, the signs and the highlighted words of the headline, and the walk-through rises flat as it is scrolled to.

### Sources

- The globe follows the idea of "Globe Type Study" (MengTo, MIT): https://21st.dev/@mengto/components/globe-study
- The leaning panes follow "Animated 3D Perspective Hero with Floating Glass Layers": https://21st.dev/@themeocean/components/animated-3d-perspective-hero-with-floating-glass-layers

Both are written again by hand, without a new dependency.

Sites studied for the category: geooptimizer.ai, geoptie.com, optimizegeo.ai, geoptimizer.io. Taken: plain, specific words and evidence near the top. Avoided: their navy gradients, white with Geist, black with purple, and paper with amber. geooptimizerai.org answered with a bot check and was not seen.

## 3. Checks on the previews

Measured on the production build:

- No sideways overflow at 1440, 1024 (landing pages), 768 and 390 px, and no text on a solid ground below WCAG AA. Text on glass was calculated against the brightest and darkest parts of the background.
- The first 12 Tab stops of each theme have a visible focus ring.
- Under reduced motion only colours change; nothing moves.
- Each scene comes to rest and then moves only with the pointer or the scroll. On the development machine all run at about 60 frames a second; with the processor slowed four times, Atlas runs at 22 to 26 and the others at 40 or more.
