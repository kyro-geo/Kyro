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

