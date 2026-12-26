/**
 * Website Scan (FR-2.15): the stored readiness checks, eligibility first. An unreachable or
 * unreadable page cannot be cited, whatever its wording, so access comes before content.
 */
import type { SiteReadiness } from "@/lib/api";

type Check = SiteReadiness["checks"][number];
export type Verdict = "Pass" | "Partly" | "Needs fixing" | "Not scored";

/** The readiness checks that decide whether an assistant can reach and read the site. */
export const ELIGIBILITY = [
  "bots",
  "sitemap",
  "https",
  "readable",
  "canonical",
  "organization",
  "local_business",
  "indexed",
  "structured_data",
  "llms_txt",
];

/** FR-2.15 eligibility checks Kyro does not run yet. Named, so their absence is not a pass. */
export const NOT_CHECKED = [
  { id: "sitemap", name: "XML sitemap" },
  { id: "https", name: "HTTPS on every page" },
  { id: "canonical", name: "Canonical tags" },
  { id: "indexed", name: "Pages indexed in Google (needs Search Console)" },
];

/**
 * A label for a check's points. Pass from 80% of its points: a display threshold, not a measured
 * one; the points themselves are shown next to it.
 */
export function verdict(check: Check): Verdict {
  if (check.max_points === 0) return "Not scored";
  const share = check.points / check.max_points;
  if (share >= 0.8) return "Pass";
  return share > 0 ? "Partly" : "Needs fixing";
}

export function groups(checks: Check[]): { eligibility: Check[]; content: Check[] } {
  const order = (c: Check) => (c.max_points === 0 ? 1 : 0); // Informational checks last.
  const sorted = [...checks].sort((a, b) => order(a) - order(b));
  return {
    eligibility: sorted.filter((c) => ELIGIBILITY.includes(c.id)),
    content: sorted.filter((c) => !ELIGIBILITY.includes(c.id)),
  };
}

export const passed = (checks: Check[]) => checks.filter((c) => verdict(c) === "Pass").length;
export const scored = (checks: Check[]) => checks.filter((c) => c.max_points > 0).length;
