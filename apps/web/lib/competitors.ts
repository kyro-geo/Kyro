/**
 * Share of Voice for the Competitors screen (FR-3.2, D-055). The server counts and bands every
 * number from stored answers; this file only turns them into words and chart positions.
 */

/** Whole percent, half up, as the server rounds the change in points. */
export const percent = (share: number) => Math.floor(share * 100 + 0.5);

export const ENGINE_NAMES: Record<string, string> = {
  all: "All",
  chatgpt: "ChatGPT",
  gemini: "Gemini",
  perplexity: "Perplexity",
  claude: "Claude",
};

export type Change = "up" | "down" | "within_noise" | null;

/** "+8 pts", "−2 pts", "no change", with whether it may be called a change (Algorithm 16). */
export function changeText(points: number | null, change: Change): string | null {
  if (points === null || change === null) return null;
  const size = `${Math.abs(points)} pt${Math.abs(points) === 1 ? "" : "s"}`;
  const moved = points > 0 ? `+${size}` : points < 0 ? `−${size}` : "no change";
  return change === "within_noise" && points !== 0 ? `${moved}, within noise` : moved;
}

/** The top of the snapshot scale: the highest upper bracket, rounded up to 10 points. */
export function scaleTop(highs: number[]): number {
  const top = Math.max(0.1, ...highs);
  return Math.min(1, Math.ceil(top * 10) / 10);
}

/** "Dec 5" in the user's language, from an ISO date, without a time zone shift. */
export function weekLabel(iso: string): string {
  const [year = 1970, month = 1, day = 1] = iso.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day)).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  });
}

/** Line colours of the trend chart: the owner first. Distinct in both themes. */
export const LINE_COLOURS = [
  "var(--color-bar)",
  "#D97A3F",
  "#4F7FE0",
  "#D9A126",
  "#9A6FD1",
  "#C9577A",
];
