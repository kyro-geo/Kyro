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

export type Piece = { text: string; changed: boolean };

/** The words of `text` that are not in `other`, in order: a longest-common-subsequence compare. */
export function changedWords(text: string, other: string): Piece[] {
  const a = text.split(/(\s+)/).filter((part, i) => part || i % 2);
  const words = a.filter((part) => part.trim());
  const others = other.split(/\s+/).filter(Boolean);
  const same = (x: string, y: string) => bare(x) !== "" && bare(x) === bare(y);
  const length = words.map(() => new Array<number>(others.length + 1).fill(0));
  length.push(new Array<number>(others.length + 1).fill(0));
  for (let i = words.length - 1; i >= 0; i--)
    for (let j = others.length - 1; j >= 0; j--)
      length[i]![j] = same(words[i]!, others[j]!)
        ? length[i + 1]![j + 1]! + 1
        : Math.max(length[i + 1]![j]!, length[i]![j + 1]!);
  const kept = new Set<number>();
  for (let i = 0, j = 0; i < words.length && j < others.length;) {
    if (same(words[i]!, others[j]!)) {
      kept.add(i);
      i++;
      j++;
    } else if (length[i + 1]![j]! >= length[i]![j + 1]!) i++;
    else j++;
  }
  const pieces: Piece[] = [];
  let at = -1;
  for (const part of a) {
    const blank = !part.trim();
    if (!blank) at++;
    const last = pieces.at(-1);
    // A space takes the state of the word before it; it is trimmed where a change ends.
    const changed = blank ? (last?.changed ?? false) : !kept.has(at);
    if (last && last.changed === changed) last.text += part;
    else {
      if (last?.changed && /\s$/.test(last.text)) {
        last.text = last.text.trimEnd();
        pieces.push({ text: ` ${part}`, changed });
      } else pieces.push({ text: part, changed });
    }
  }
  return pieces;
}

const bare = (word: string) => word.toLocaleLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
