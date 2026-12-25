/**
 * The AI Queries table (FR-2.12), worked out from the stored answers only. Weekly first runs make
 * the rate and its band, as in the score (D-044); re-runs are marked and shown, never counted.
 */
import type { Question, Result } from "@/lib/api";

export type Impact = "High" | "Medium" | "Low";
export type Instead = { name: string; kind: "brand" | "source" };
export type Row = {
  id: string;
  question: string;
  funnel: Result["funnel_stage"];
  branded: boolean;
  /** Set while a new question is not asked weekly yet: the Monday it starts (BR-22). */
  countsFrom: string | null;
  pinned: boolean;
  /** Null until at least one answer is in and read. */
  mentioned: boolean | null;
  namedBy: number;
  read: number;
  engines: number;
  rerun: boolean;
  /** Every weekly run of it failed: nothing to show, and nothing is waiting either. */
  failed: boolean;
  instead: Instead[];
  impact: Impact | null;
  answers: Result[];
};

/** Wilson 95% interval in percent (Algorithm 2), as the server computes it for scores. */
export function wilson(k: number, n: number): [number, number] {
  if (n === 0) return [0, 100];
  const z = 1.959964;
  const p = k / n;
  const middle = p + (z * z) / (2 * n);
  const spread = z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n));
  const scale = 1 + (z * z) / n;
  return [
    Math.max(0, ((middle - spread) / scale) * 100),
    Math.min(100, ((middle + spread) / scale) * 100),
  ];
}

/**
 * FR-2.12: from the funnel stage and whether a competitor was named instead. A rule of thumb to
 * order the list, not a measured effect.
 */
export function impact(mentioned: boolean, funnel: Row["funnel"], rival: boolean): Impact {
  if (mentioned) return funnel === "decision" ? "High" : "Medium";
  if (!rival) return "Low";
  return funnel === "awareness" ? "Medium" : "High";
}

export function rows(results: Result[], questions: Question[], engine: string | null): Row[] {
  const shown = results.filter((r) => engine === null || r.engine === engine);
  return questions
    .filter((q) => q.status === "active")
    .map((q) => {
      const answers = shown.filter((r) => r.prompt_id === q.id);
      const first = answers.filter((r) => r.run_no === 1);
      const read = first.filter((r) => r.mentioned !== null);
      const namedBy = read.filter((r) => r.mentioned).length;
      const mentioned = read.length ? namedBy > 0 : null;
      const names = new Map<string, Instead>();
      for (const r of read) {
        for (const b of r.businesses)
          if (!b.is_own) names.set(b.name, { name: b.name, kind: "brand" });
        for (const s of r.sources)
          if (!s.is_own && !names.has(s.domain))
            names.set(s.domain, { name: s.domain, kind: "source" });
      }
      const instead = [...names.values()]
        .sort((a, b) => (a.kind === b.kind ? 0 : a.kind === "brand" ? -1 : 1))
        .slice(0, 3);
      return {
        id: q.id,
        question: q.text,
        funnel: answers[0]?.funnel_stage ?? null,
        branded: q.is_branded,
        countsFrom: q.counts_from,
        pinned: q.pinned,
        mentioned,
        namedBy,
        read: read.length,
        engines: new Set(first.map((r) => r.engine)).size,
        rerun: answers.some((r) => r.run_no > 1),
        failed: first.length > 0 && first.every((r) => r.status === "failed"),
        instead: mentioned === false ? instead : [],
        impact:
          mentioned === null
            ? null
            : impact(
                mentioned,
                answers[0]?.funnel_stage ?? null,
                instead.some((i) => i.kind === "brand"),
              ),
        answers,
      };
    });
}

/** How many questions named the brand on at least one engine, of those with a read answer. */
export function summary(table: Row[]): { k: number; n: number; low: number; high: number } | null {
  const read = table.filter((r) => r.mentioned !== null);
  if (!read.length) return null;
  const k = read.filter((r) => r.mentioned).length;
  const [low, high] = wilson(k, read.length);
  return { k, n: read.length, low, high };
}
