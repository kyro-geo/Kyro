/** Words and numbers for Results (FR-8.8, BR-27, BR-36, D-070). Every value comes from the API. */

export type Verdict =
  | "not_live"
  | "too_early"
  | "helped"
  | "unclear"
  | "lower"
  | "no_visible_change"
  | "higher_after"
  | "lower_after";

export const VERDICT_LABELS: Record<Verdict, string> = {
  not_live: "Not live yet",
  too_early: "Too early",
  helped: "Helped",
  unclear: "Unclear",
  lower: "Lower",
  no_visible_change: "No visible change yet",
  higher_after: "Higher after you published",
  lower_after: "Lower after you published",
};

/** The tag colour: only a held-out verdict beyond its band gets a colour. */
export const VERDICT_TONES: Record<Verdict, "success" | "error" | "warning" | ""> = {
  not_live: "",
  too_early: "warning",
  helped: "success",
  unclear: "",
  lower: "error",
  no_visible_change: "",
  higher_after: "",
  lower_after: "",
};

/** Why a row has no verdict yet, or why it is Unclear, in plain words. */
export function reasonText(reason: string | null | undefined, snapshots: number): string | null {
  switch (reason) {
    case "few_snapshots":
      return `${snapshots} of 3 weekly snapshots after the change so far.`;
    case "few_questions":
      return "Too few tracked questions on one side to tell a change from noise.";
    case "no_spread":
      return "Every question moved by exactly the same amount, so there is no band to show.";
    case "ended_early":
      return "You changed this page again before 3 weekly snapshots, so this test ended without a verdict.";
    case "own_rate_opposite":
      return "Your page's own rate did not move the same way, so Kyro does not call it a win.";
    default:
      return null;
  }
}

/** Signed whole percentage points, from rate units (0.1 is 10 points). */
export function points(rate: number): string {
  const value = Math.round(rate * 100);
  return `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value)}`;
}

/**
 * The band for display, cut to what is possible: a difference of two changes lies between -200
 * and +200 points, and one before-and-after change between -100 and +100.
 */
export function shownBand(low: number, high: number, heldOut: boolean): [number, number] {
  const limit = heldOut ? 2 : 1;
  return [Math.max(-limit, low), Math.min(limit, high)];
}

export const counted = (k: number, n: number) => `${k} of ${n}`;
