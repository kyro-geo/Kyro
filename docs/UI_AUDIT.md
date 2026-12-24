# UI audit: the app against the prototype

Compares every screen of `apps/web` with `inputs/Kyro_product.html`, in the light and dark themes, at 1280 px and 360 px. Started 24 December 2026.

**How it was checked.** The prototype and the app were rendered with Playwright and compared side by side: 38 app routes in four variants (152 pictures) before the work, and the same set again after it. The app ran on the local Docker stack with blank provider keys and made-up local accounts, never on the main database. No paid or live provider was called.

**Weight.** High: a customer notices, or it hides an action. Medium: visible drift. Low: detail.

All numbers and names in the prototype are sample data. Where the prototype shows a number that Kyro has not measured, Kyro shows its empty state (CLAUDE.md, Section 2.3). That is never counted as a difference.

## Shared foundation

| Difference found | Weight | State |
|---|---|---|
| Palette and dark palette | – | Already matched the prototype |
| Body text 14 px instead of 15 px | Medium | Fixed |
| Sidebar had no icons, no locks on locked screens, no "Public site" group with Landing page and Settings | High | Fixed |
| Theme button was a square text button; it is a round moon or sun | Medium | Fixed |
| A "Sign out" button stood where the avatar with initials belongs | Medium | Fixed: the avatar opens a menu with Settings and Sign out (D-110) |
| Tables had their own style on each screen, without the uppercase muted headers and row lines | Medium | Fixed: one global table style |
| Tabs, engine pills, the Chart/Table control and switches were plain buttons or browser checkboxes | Medium | Fixed: global `tabs`, `pill`, `segmented` and `switch` styles |
| Lock states were a line of text; the prototype has a centred lock page with reasons and two buttons, and a covered card | High | Fixed. Kyro covers grey shapes, not sample numbers (D-110) |
| Cards had no hover shadow | Low | Fixed |
| Phone width: the prototype hides its navigation below 800 px | – | Kept Kyro's menu button (D-110) |

## Public site, sign-in and setup

| Screen | Difference found | Weight | State |
|---|---|---|---|
| All public pages | Flat header bar; the prototype has a floating rounded bar with the links in a pill | High | Fixed. "Sign in" stays next to "Get started"; the prototype has no direct way to sign in |
| All public pages | Footer columns Product, Resources, Legal; the prototype has Measure, Improve, Account | Medium | Fixed, as links to the page that explains each feature. Legal stays as a fourth column because Stripe and Safepay require it |
| Landing | Hero, dark walk-through band, pricing cards, address band and article art were missing or plain | High | Fixed |
| Landing | The demo shows an invented company, a rising chart and the scores 47, 52 and "9 of 30 answers", under "Watch one site go from unnamed to cited" | – | Kept out (D-082, BR-27). The four steps keep their layout and show the shape of each result. The heading is "Watch the four moves Kyro runs on a site" |
| Landing | The demo moves on by itself | Low | Same, with a pause button. It stays still for people who ask for less motion |
| Pricing | Plain cards and toggles | High | Fixed: Pro is the dark "Most complete" card. Plan lines come from the plans configuration, so they are more literal than the prototype's |
| Documentation | Opened on a list without the page header; plain side list | Medium | Fixed. The first page lists every page; the prototype opens "Overview" there |
| Blog and articles | No featured article, category art or source cards | Medium | Fixed. Dates are the real publishing dates (D-082) |
| Legal pages | Not in the prototype | – | Same type and spacing as articles, with the "Draft" note |
| Sign in, sign up | No theme button and no password hint bars | Medium | Fixed |
| Sign up | Full name and a terms checkbox | Medium | Not built: both need a change on the server. Listed below |
| Sign in | "Forgot password?" | High | Not built (`BACKLOG.md`) |
| Setup | No lines between the steps; no Back on the first step | Medium | Fixed: Back on the first step returns to the landing page |
| Setup | Four steps instead of six; questions in one list instead of topics with checkboxes; no "Advanced details" and no competitor step | Medium | Structure of the stored setup, not of the page. Listed below |
| Google and GitHub buttons | Hidden while the providers are off | – | Deliberate: a button that cannot work is not shown |

