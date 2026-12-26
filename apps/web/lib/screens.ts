/** The prototype's order and signs. `feature` is what locks the screen on a smaller plan. */
export const SCREENS = [
  { id: "dashboard", sign: "▦", name: "Dashboard", href: "/dashboard" },
  { id: "scan", sign: "◎", name: "Website Scan", href: "/scan" },
  { id: "queries", sign: "🔍", name: "AI Queries", href: "/queries" },
  {
    id: "competitors",
    sign: "⇄",
    name: "Competitors",
    href: "/competitors",
    feature: "share_of_voice",
  },
  { id: "improve", sign: "✦", name: "Improve Pages", href: "/improve" },
  { id: "results", sign: "✔", name: "Results", href: "/results", feature: "results" },
  { id: "blog", sign: "✎", name: "Blog Writer", href: "/blog-writer" },
  { id: "pages", sign: "▤", name: "Page Builder", href: "/page-builder", feature: "page_builder" },
  { id: "offsite", sign: "🔗", name: "Off-Site", href: "/offsite" },
] as const;
