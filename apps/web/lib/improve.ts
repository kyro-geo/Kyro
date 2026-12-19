/**
 * Improve Pages (FR-4.1 to FR-4.13): words and order for the screen. Every number comes from the
 * API; this file only names states.
 */
import type { ChangeMeasure, OptEdit } from "@/lib/api";

/** BR-43: the evidence order of fixes. Guidance, not a measurement. */
export const FIX_ORDER = [
  ["Eligibility", "Crawlable and readable without JavaScript"],
  ["Verified specifics", "Prices, timelines and real statistics with their source"],
  ["Answer first", "A short answer at the top of the page"],
  ["Wording and style", "Last: small, inconsistent gains in the research"],
] as const;

export const VERDICT: Record<OptEdit["verdict"], { label: string; tag: string }> = {
  accepted: { label: "Accepted", tag: "tag success" },
  placeholder: { label: "Needs a fact", tag: "tag warning" },
  flagged: { label: "Flagged", tag: "tag warning" },
  rejected: { label: "Rejected", tag: "tag error" },
};

export const MEASURE: Record<ChangeMeasure["state"], string> = {
  not_live: "Not live yet",
  waiting: "Waiting for enough weekly snapshots",
  no_visible_change: "No visible change yet",
  higher_after: "Mentioned more often after you published",
  lower_after: "Mentioned less often after you published",
};

/** "3 of 16 (19%, 95% band 7% to 43%)", or "Not measured yet". */
export function rate(r: ChangeMeasure["before"]): string {
  if (r.rate === null || r.low === null || r.high === null) return "Not measured yet";
  const pct = (v: number) => `${Math.round(v * 100)}%`;
  return `${r.mentioned} of ${r.answers} (${pct(r.rate)}, 95% band ${pct(r.low)} to ${pct(r.high)})`;
}

/** Edits the owner may still decide: a rejected edit is final, a stale one must be regenerated. */
export const decidable = (e: OptEdit) => e.verdict !== "rejected" && !e.decision && !e.stale;
