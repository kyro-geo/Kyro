# Labelling format for the Phase 3 evaluations

`make eval` reads the files below. One JSON object per line (JSONL). A file that is missing or has too few rows makes its evaluation report **Not run**: no result is ever made up. Labels are written by people, never by Kyro or by an AI.

Label only from what the answer says. When unsure, ask a second labeller; do not guess.

## Evaluation 1: `labels/parse.jsonl` (100 answers)

Start from `eval/work/parse_to_label.jsonl`, written by `uv run python eval/export_answers.py`. That file holds customers' answers, so it stays on your machine (`eval/work/` is not committed). For each row, fill in `labeller` and `label`, then copy only `id`, `labeller` and `label` into `labels/parse.jsonl`:

```json
{"id": "<probe run id>", "labeller": "AB", "label": {"mentioned": true, "rank": 2, "sentiment": "neutral"}}
```

- `mentioned`: the answer names the brand, or one of its aliases, as a business.
- `rank`: the brand's place among the businesses named, counting from 1 in reading order. `null` when it is not named.
- `sentiment`: `promoted` (recommended), `neutral`, `caveated` (named with a warning or limit), `negative`, or `absent` (not named).

The parser's own readings for the same IDs are in `predictions/parse.jsonl`, also written by the export.

## Evaluation 2: `labels/accuracy.jsonl` (50 claims, two labellers each)

```json
{"id": "<claim id>", "labeller": "AB", "verdict": "contradicted"}
```

Each claim needs two rows, one per labeller. `verdict` is `supported` (the business's own pages or owner-provided facts confirm it), `contradicted` (they say otherwise), or `unverifiable` (no evidence either way). The system's verdicts go in `predictions/accuracy.jsonl` as `{"id": ..., "verdict": ...}`. Accuracy Check is not built yet, so this evaluation waits for it.

## Evaluation 7: `labels/repeatability.jsonl` (30 planned pairs)

Measured, not labelled by hand: the export writes one row per pair of answers to the same question on the same engine in the same week.

```json
{"question_id": "...", "engine": "gemini", "week": "2026-12-14", "first": true, "second": false, "planned": true}
```

`planned` is true only when the second measurement was planned in advance (a spot-check or a repeat run of the whole panel). Re-runs after a flip are listed with `planned` false and left out of the result, because they are chosen for being unstable (D-044).

## Evaluation 8: `labels/api_gap.jsonl` (30 questions)

A person asks each question in the consumer app (signed out, the same city, the same day) and compares it with Kyro's stored API answer:

```json
{"question": "Who are the best accountants in Lahore?", "engine": "chatgpt", "day": "2026-12-21", "api_mentioned": true, "app_mentioned": false, "labeller": "AB"}
```

Use a business you are allowed to name in the repository, such as the team's own test brand. Do not put a customer's name here.
