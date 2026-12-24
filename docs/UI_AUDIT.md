# UI audit: the app against the prototype

Compares every screen of `apps/web` with `inputs/Kyro_product.html`, in the light and dark themes, at 1280 px and 360 px. Started 24 December 2026.

**How it was checked.** The prototype and the app were rendered with Playwright and compared side by side: 38 app routes in four variants (152 pictures) before the work, and the same set again after it. The app ran on the local Docker stack with blank provider keys and made-up local accounts, never on the main database. No paid or live provider was called.

**Weight.** High: a customer notices, or it hides an action. Medium: visible drift. Low: detail.

All numbers and names in the prototype are sample data. Where the prototype shows a number that Kyro has not measured, Kyro shows its empty state (CLAUDE.md, Section 2.3). That is never counted as a difference.

## Shared foundation

| Difference found                                                                                                        | Weight | State                                                             |
| ----------------------------------------------------------------------------------------------------------------------- | ------ | ----------------------------------------------------------------- |
| Palette and dark palette                                                                                                | –      | Already matched the prototype                                     |
| Body text 14 px instead of 15 px                                                                                        | Medium | Fixed                                                             |
| Sidebar had no icons, no locks on locked screens, no "Public site" group with Landing page and Settings                 | High   | Fixed                                                             |
| Theme button was a square text button; it is a round moon or sun                                                        | Medium | Fixed                                                             |
| A "Sign out" button stood where the avatar with initials belongs                                                        | Medium | Fixed: the avatar opens a menu with Settings and Sign out (D-110) |
| Tables had their own style on each screen, without the uppercase muted headers and row lines                            | Medium | Fixed: one global table style                                     |
| Tabs, engine pills, the Chart/Table control and switches were plain buttons or browser checkboxes                       | Medium | Fixed: global `tabs`, `pill`, `segmented` and `switch` styles     |
| Lock states were a line of text; the prototype has a centred lock page with reasons and two buttons, and a covered card | High   | Fixed. Kyro covers grey shapes, not sample numbers (D-110)        |
| Cards had no hover shadow                                                                                               | Low    | Fixed                                                             |
| Phone width: the prototype hides its navigation below 800 px                                                            | –      | Kept Kyro's menu button (D-110)                                   |

## Public site, sign-in and setup

| Screen                    | Difference found                                                                                                                                | Weight | State                                                                                                                                                  |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| All public pages          | Flat header bar; the prototype has a floating rounded bar with the links in a pill                                                              | High   | Fixed. "Sign in" stays next to "Get started"; the prototype has no direct way to sign in                                                               |
| All public pages          | Footer columns Product, Resources, Legal; the prototype has Measure, Improve, Account                                                           | Medium | Fixed, as links to the page that explains each feature. Legal stays as a fourth column because Stripe and Safepay require it                           |
| Landing                   | Hero, dark walk-through band, pricing cards, address band and article art were missing or plain                                                 | High   | Fixed                                                                                                                                                  |
| Landing                   | The demo shows an invented company, a rising chart and the scores 47, 52 and "9 of 30 answers", under "Watch one site go from unnamed to cited" | –      | Kept out (D-082, BR-27). The four steps keep their layout and show the shape of each result. The heading is "Watch the four moves Kyro runs on a site" |
| Landing                   | The demo moves on by itself                                                                                                                     | Low    | Same, with a pause button. It stays still for people who ask for less motion                                                                           |
| Pricing                   | Plain cards and toggles                                                                                                                         | High   | Fixed: Pro is the dark "Most complete" card. Plan lines come from the plans configuration, so they are more literal than the prototype's               |
| Documentation             | Opened on a list without the page header; plain side list                                                                                       | Medium | Fixed. The first page lists every page; the prototype opens "Overview" there                                                                           |
| Blog and articles         | No featured article, category art or source cards                                                                                               | Medium | Fixed. Dates are the real publishing dates (D-082)                                                                                                     |
| Legal pages               | Not in the prototype                                                                                                                            | –      | Same type and spacing as articles, with the "Draft" note                                                                                               |
| Sign in, sign up          | No theme button and no password hint bars                                                                                                       | Medium | Fixed                                                                                                                                                  |
| Sign up                   | Full name and a terms checkbox                                                                                                                  | Medium | Not built: both need a change on the server. Listed below                                                                                              |
| Sign in                   | "Forgot password?"                                                                                                                              | High   | Not built (`BACKLOG.md`)                                                                                                                               |
| Setup                     | No lines between the steps; no Back on the first step                                                                                           | Medium | Fixed: Back on the first step returns to the landing page                                                                                              |
| Setup                     | Four steps instead of six; questions in one list instead of topics with checkboxes; no "Advanced details" and no competitor step                | Medium | Structure of the stored setup, not of the page. Listed below                                                                                           |
| Google and GitHub buttons | Hidden while the providers are off                                                                                                              | –      | Deliberate: a button that cannot work is not shown                                                                                                     |

## Dashboard, AI Queries, Accuracy Check, Website Scan

| Screen         | Difference found                                                                                                     | Weight | State                                                                                                                                                                   |
| -------------- | -------------------------------------------------------------------------------------------------------------------- | ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Dashboard      | Order and grouping of cards; graphs were small columns side by side                                                  | High   | Fixed: the prototype's order, and full-width line graphs with the same data as a table                                                                                  |
| Dashboard      | Google cards repeated the source; the "undercounted" note had the wrong colour                                       | Medium | Fixed. Each card still says "Your accounts" and its dates                                                                                                               |
| Dashboard      | Combined Visibility Index, its weekly change and formula                                                             | High   | Not shown: Kyro does not measure Google presence yet, so the card shows the Measured Score and says why there is no index                                               |
| Dashboard      | Measured Score of every engine; share of voice; top 5 competitors with estimated traffic; accuracy note; period menu | Medium | Not built on this screen. Share of voice is on Competitors, every engine is in the report, claims are in AI Queries. "Who the engine names" stands in for the first two |
| Dashboard      | Questions and answers list, and Export PDF, are not in the prototype                                                 | –      | Kept: the answers are the evidence for the score                                                                                                                        |
| AI Queries     | Answers were a list; the prototype has a card with two tabs, engine pills and a table                                | High   | Fixed. Answers open in a row across the table                                                                                                                           |
| AI Queries     | "Your brand appeared in 42% of AI answers"                                                                           | –      | Kyro says "Named in 33% of the questions asked", because it counts questions, not answers                                                                               |
| AI Queries     | "+ Test new query"                                                                                                   | Medium | Not built. Listed below                                                                                                                                                 |
| Accuracy Check | Was a separate card under the questions                                                                              | Medium | Fixed: it is the second tab                                                                                                                                             |
| Website Scan   | Checks were lists without an action                                                                                  | High   | Fixed: tables with Check, Result and Action, and a link to Improve Pages                                                                                                |
| Website Scan   | 17 checks                                                                                                            | –      | Kyro shows the checks it runs, with their points, and names the ones it does not run                                                                                    |

## Competitors, Improve Pages, Results

| Screen        | Difference found                                                                                                                                             | Weight | State                                                                                                                                                  |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Competitors   | Refresh and Collapse sat apart from the section heading; chips were large cards; engine choices, Chart and Table were plain buttons; the trend had no legend | High   | Fixed                                                                                                                                                  |
| Competitors   | "Named in 9 of 50 answers" on each chip                                                                                                                      | Low    | The chip says whether the site was read. The counts are in the Share of Voice bars                                                                     |
| Competitors   | "Cover this topic" on New competitor pages, and the page's title                                                                                             | Medium | Not built: the API returns the address, the competitor and the date                                                                                    |
| Competitors   | Adding a competitor asks for its website too                                                                                                                 | –      | Kept: Kyro reads the site to find topic gaps                                                                                                           |
| Improve Pages | Fix order was a list in a side column; edits had no Before and After panels; the checks of a page were not shown at all                                      | High   | Fixed: four steps with their open checks, tasks beside the edit, a Fixed page card, and tabs                                                           |
| Improve Pages | Tabs for FAQs, JSON-LD and Evidence, "Add fact", a preview of the fixed page, Copy HTML, credits left in the title row                                       | Medium | Not built as separate parts. An FAQ is shown as an edit, the API that builds JSON-LD for a page has no screen yet, and the usage tab shows the credits |
| Results       | Small numbers, the method as one long list, one card for the two later checks                                                                                | Medium | Fixed: four large numbers, three columns, a row per change, two cards                                                                                  |
| Results       | "AI-referral visits: 410 in 30 days"                                                                                                                         | –      | Not shown on this screen; the dashboard has the visits                                                                                                 |

## Blog Writer, Off-Site, Page Builder

| Screen       | Difference found                                                                                                          | Weight | State                                                                                                                             |
| ------------ | ------------------------------------------------------------------------------------------------------------------------- | ------ | --------------------------------------------------------------------------------------------------------------------------------- |
| Blog Writer  | Priority and status were plain words, no action column, no fact-guard card, the generate button had the ordinary colour   | Medium | Fixed. The fact-guard card shows the open draft's own counts                                                                      |
| Blog Writer  | "Edit, and publish to your connected platform"                                                                            | –      | Never shown: Kyro does not publish (CLAUDE.md Section 2). It says "Kyro drafts; you publish"                                      |
| Blog Writer  | Topic search, source column, credits left above the title                                                                 | Low    | Not built                                                                                                                         |
| Blog Writer  | One "Create" card with a choice of mode                                                                                   | Low    | Kyro opens the brief of a topic first; "Write my own" is its own card                                                             |
| Off-Site     | Summary was one card; no score bar; status colours; draft allowance was only inside a workspace; no Collapse on a section | Medium | Fixed                                                                                                                             |
| Off-Site     | Subreddit list as a filter, search and sort of threads                                                                    | Low    | Not built. The communities are listed above the table                                                                             |
| Off-Site     | Red banner "Your Reddit presence can grow" with "Fix Reddit"                                                              | –      | Left out: a promise-like claim without a measurement (BR-27)                                                                      |
| Page Builder | The warning was shown as an error; no "Check before you publish" card                                                     | Medium | Fixed. The card says what is checked; the prototype's "4 of 4 pass" is sample data, and real results are in the batch's own table |
| Page Builder | Search patterns                                                                                                           | Low    | Not built                                                                                                                         |

## Settings, admin, status, report

| Screen                           | Difference found                                                                                                | Weight | State                                                                                              |
| -------------------------------- | --------------------------------------------------------------------------------------------------------------- | ------ | -------------------------------------------------------------------------------------------------- |
| Profile                          | Three narrow columns; the email box filled the card                                                             | Medium | Fixed: two columns. The email keeps its own card, because changing it sends confirmation links     |
| Brands                           | "Measured weekly"                                                                                               | –      | Kyro says "Measured": Free measures once                                                           |
| Plan & billing                   | The chosen currency and period could not be read; the current plan was a plain line; prices had the text colour | High   | Fixed: pills, a current-plan card, prices in the accent colour, full-width buttons                 |
| Plan & billing                   | "Downgrade" on the Free card, "Visa ending 4421", a separate billing email                                      | –      | Cancel plan does the first. Kyro stores no card data: Stripe's portal shows the card and the email |
| Usage                            | Thin meters without a percentage; no "What uses credits" and "Need more this month?" cards                      | Medium | Fixed. Costs come from the plans configuration                                                     |
| Usage                            | Answers per engine this week, pages per scan, competitors, non-credit activity                                  | Low    | Not built: the usage API does not return them                                                      |
| Connections                      | The box for deleting Google data was out of line                                                                | Low    | Fixed                                                                                              |
| Notifications                    | Oversized checkboxes and full-width Save buttons                                                                | High   | Fixed: switches. Each keeps its own Save, so a change is always confirmed by the server            |
| Security & data                  | Password form in three columns; Delete was not red                                                              | Medium | Fixed                                                                                              |
| Security & data                  | Two-factor sign-in, the place of a session or an event                                                          | Medium | Not built. Two-factor says "Not available yet"; Kyro stores no location                            |
| Admin, status, report, not found | Not in the prototype                                                                                            | –      | Use the same cards, tabs, tags and tables                                                          |

## Not built, listed for later

These parts of the prototype are features, not styling. This work did not add them.

- Sign-up: full name, terms checkbox, Turnstile. Sign-in: "Forgot password?" and password reset.
- Setup: topic groups with checkboxes, advanced details, a step for competitors.
- The assistant (chat button on every screen).
- Dashboard: Combined Visibility Index, period menu, top 5 competitors with estimated traffic.
- AI Queries: "Test new query".
- Competitors: "Cover this topic" for new competitor pages.
- Improve Pages: a JSON-LD tab, an Evidence tab with "Add fact", a preview of the fixed page.
- Blog Writer, Off-Site, Page Builder: search, filter and sort of the tables.
- Settings: two-factor sign-in, a monthly PDF by email, answers per engine.

## Final comparison, 24 December 2026

Every Kyro screen was rendered again after the last change with Playwright, at 1280 px and 360 px, in the light and dark themes: the public pages, sign-in, setup, the nine screens of the app on Pro, the same screens on Free with their locks, all seven Settings tabs, the PDF report, admin and status. The prototype was rendered the same way. The images were compared by eye, and the script checked every page for sideways scroll: there is none.

| Found in the last comparison | State |
|---|---|
| The customer's own brand had the second colour in Share of Voice, and a brand could have one colour in the bars and another in the trend | Fixed: your own brand is always the first colour, and each brand keeps its colour in the bars, the lines and the legend |
| The cards of the PDF report touched each other | Fixed |
| The brand limit stood inside the sentence | Fixed: on the right, as in the prototype |

What still differs is in the tables above, marked "Not built" or explained, and in the list "Not built, listed for later". Decision D-110 records the differences that are deliberate.

The renders used the local Docker stack, blank provider keys and made-up accounts, so these states were not seen on real data: a trend of more than two weeks, several engines at once, invoices, an open checkout, the "Continue with Google" and "Continue with GitHub" buttons (hidden without keys), and a connected GitHub repository.
