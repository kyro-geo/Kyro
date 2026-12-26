/** The prototype's order. `id` also names the sign (components/icon.tsx). `feature` is what locks the screen on a smaller plan. */
export const SCREENS = [
  { id: "dashboard", name: "Dashboard", href: "/dashboard" },
  { id: "scan", name: "Website Scan", href: "/scan" },
  { id: "queries", name: "AI Queries", href: "/queries" },
  {
    id: "competitors",

    name: "Competitors",
    href: "/competitors",
    feature: "share_of_voice",
  },
  { id: "improve", name: "Improve Pages", href: "/improve" },
  { id: "results", name: "Results", href: "/results", feature: "results" },
  { id: "blog", name: "Blog Writer", href: "/blog-writer" },
  { id: "pages", name: "Page Builder", href: "/page-builder", feature: "page_builder" },
  { id: "offsite", name: "Off-Site", href: "/offsite" },
] as const;
