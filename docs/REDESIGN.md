# Redesign: findings and themes

Findings from 25 December 2026, and what the redesign did about them.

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

## 2. The result

The owner compared four themes in two rounds and chose Vitrine with its own layout, with the moving walk-through of the original page in "From a web address to a clear next step" (D-129). The previews and the other themes were removed. `docs/DESIGN.md` describes the design as built.

Later the same day the owner had Vitrine taken off `main` and chose the board, in the colours of Vitrine, as the final design (D-130). It went to `main` with the layout of the prototype (D-131).

What happened to the ten problems:

| Problem | Now |
| --- | --- |
| 1. The look belongs to no product | Petrol, daylight and the board; Archivo |
| 2. Every dashboard card has the same weight | Twelve columns; the score is first and largest |
| 3. The band is small grey text | Drawn on the scale beside the score |
| 4. Mixed icons | One set in `components/icon.tsx` |
| 5. Text is too small | Not changed on dense tables |
| 6. Values outside the tokens | Colours, corners and shadows come from the tokens; font sizes are still set per screen |
| 7. No loading or error pages | Loading frame, error pages, and a message when the server does not answer |
| 8. Buttons do not react | Press and hover on all buttons |
| 9. Tables on phones | Scroll inside their pane; not redesigned |
| 10. Empty login page, half-empty add-ons card | Login sits on the daylight; the add-ons card is gone (D-127) |
