# Redesign: findings and themes

Branch `redesign/ui`. The layout stays; colour, type, corners, motion and component states change (D-123). Previews: `/theme-preview` (temporary).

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

Every theme has a light and a dark mode, because the site keeps its switch. The first mode named is the one it was designed for; the palette is for that mode.

|                         | Gauge                                                             | Roll Call                                                          | Blue Pencil                          | Signboard                                                          |
| ----------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------------ | ------------------------------------ | ------------------------------------------------------------------ |
| Idea                    | Kyro as a measuring instrument: a reading and its tolerance       | A departures-style board: a lit tile means the assistant named you | An AI answer marked up by an editor  | The painted shop signs of Pakistan: getting your name seen         |
| Main mode               | Light                                                             | Dark                                                               | Light                                | Light                                                              |
| Background, surface     | `#eef1f0`, `#ffffff`                                              | `#0d1411`, `#15201b`                                               | `#ffffff`, `#ffffff`                 | `#e6f0ea`, `#ffffff`                                               |
| Text, muted, border     | `#14191a`, `#536061`, `#c2cac9`                                   | `#edf3ec`, `#a3b5ab`, `#2b3b34`                                    | `#1a1d23`, `#586070`, `#d3d9e3`      | `#0b2a20`, `#486156`, `#b5cabf`                                    |
| Accent                  | `#c4360a`                                                         | `#ffbd3e`                                                          | `#0a55bf`                            | `#c02320` with `#ffc727` and `#0a4b39`                             |
| Success, warning, error | `#1b6b45`, `#6f4a00`, `#a3123f`                                   | amber tile `#ffbd3e`, dim tile `#213029`, `#ff9d94`                | `#1a6e45`, `#7a4a00`, `#b3261e`      | `#0b5a34`, `#6b4300`, `#a01c19`                                    |
| Type                    | Archivo, wide; Martian Mono for figures                           | Sofia Sans Extra Condensed; Sofia Sans                             | Literata; Hanken Grotesk             | Lalezar; Readex Pro                                                |
| Corners, depth          | 2 to 3 px, ruled lines                                            | 4 to 6 px, flat tiles                                              | 6 to 8 px, thin lines                | 11 to 16 px, painted inner line                                    |
| Density                 | As the original                                                   | As the original, larger headings                                   | As the original                      | As the original                                                    |
| Motion                  | Precise: bars settle on a reading                                 | Mechanical: tiles turn in order                                    | Calm: one stroke of the pencil       | Confident: painted from left to right                              |
| Signature moment        | The headline's wide guess closes to the measured range on a ruler | "Named" tiles turn over, one after another                         | The highlighter crosses "AI answers" | The sign "AI answers" is painted                                   |
| Strength                | Shows honest measurement best                                     | Strongest from the back of a room                                  | Easiest to read for long             | Belongs to its customers; no competitor looks like it              |
| Risk                    | Can feel cold                                                     | A dark, loud board can tire on long pages                          | The least surprising                 | Must stay restrained in the app, and red must not read as an error |

### References

| Theme       | Reference                                                                                                                   | What was taken                                    |
| ----------- | --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------- |
| Gauge       | https://teenage.engineering                                                                                                 | Few colours, small precise marks                  |
| Gauge       | https://service-manual.ons.gov.uk/data-visualisation/guidance/showing-uncertainty-in-charts                                 | Show the range together with the estimate         |
| Roll Call   | https://www.vestaboard.com (top of the page only)                                                                           | Tiles that turn to a new state                    |
| Roll Call   | https://data.europa.eu/apps/data-visualisation-guide/frequencies (search summary only)                                      | Countable units instead of a smooth bar           |
| Blue Pencil | https://ia.net/writer                                                                                                       | Reading comes first; one accent                   |
| Blue Pencil | https://web.hypothes.is                                                                                                     | Marks on top of a text                            |
| Signboard   | https://www.thenews.com.pk/tns/detail/564428-painted-town-red, https://herald.dawn.com/news/1153417 (search summaries only) | Heavy hand-painted letters, red, yellow and green |
| All         | https://peec.ai, https://www.tryprofound.com, https://otterly.ai                                                            | The look of the category, to stay away from it    |

Dribbble, Pinterest, Mobbin and Awwwards could not be used. Screenshots from them are welcome.

**Recommendation: Signboard.** Kyro helps a business get its name in front of buyers, which is what a painted shop sign does, and it is the only theme that could not belong to another product.

## 3. Checks on the previews

Measured on the production build at 1440, 768 and 390 px in the main mode, and at 1440 in the other mode: no sideways overflow and no text below WCAG AA. The first 12 Tab stops of each theme have a visible focus ring. No animation runs under reduced motion.
