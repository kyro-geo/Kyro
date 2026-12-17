"""Set the scale that turns similarity into readiness points (W-05).

Usage: uv run python eval/relevance.py
"""

import json
import statistics
from pathlib import Path

from kyro_api.crawler.embed import cosine, local_embedder


def scores(rows: list[list[str]]) -> tuple[list[float], list[float]]:
    embed = local_embedder()
    good, bad = [], []
    for question, match, other in rows:
        q, m, o = embed([question, match, other])
        good.append(cosine(q, m))
        bad.append(cosine(q, o))
    return good, bad


def report(name: str, good: list[float], bad: list[float]) -> None:
    print(f"\n{name}: {len(good)} pairs")
    for label, values in (("answers", good), ("does not answer", bad)):
        cuts = statistics.quantiles(values, n=10)
        print(
            f"  {label:16} min {min(values):.2f}  p10 {cuts[0]:.2f}  median "
            f"{statistics.median(values):.2f}  p90 {cuts[8]:.2f}  max {max(values):.2f}"
        )
    best = max(
        (sum(g >= t for g in good) + sum(b < t for b in bad), -t)
        for t in sorted({round(v, 2) for v in good + bad})
    )
    print(f"  best single limit {-best[1]:.2f}: {best[0]} of {2 * len(good)} right")


def main() -> None:
    data = json.loads((Path(__file__).parent / "relevance_pairs.json").read_text("utf-8"))
    report("Question and passage", *scores(data["pairs"]))
    report("Question and question", *scores(data["questions"]))


if __name__ == "__main__":
    main()
