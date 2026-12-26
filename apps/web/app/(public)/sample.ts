import { ENGINE_NAMES } from "@/lib/competitors";

/** The made-up result that the landing page draws, by engine: which of six questions name the
 * business. It is always labelled as a sample; nothing here was measured (D-082, D-130). */
const NAMED: Record<string, number[]> = {
  gemini: [1, 0, 0, 0, 0, 1],
  chatgpt: [1, 1, 1, 0, 0, 0],
  perplexity: [1, 0, 1, 0, 1, 0],
  claude: [0, 0, 1, 0, 0, 0],
};

export const SAMPLE = Object.entries(NAMED).map(([id, named]) => ({
  name: ENGINE_NAMES[id] ?? id,
  named: named.map(Boolean),
}));
export const QUESTIONS = 6;
