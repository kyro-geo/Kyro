"""Nightly live smoke test: asks each engine that has a key one neutral question, to notice when a
provider changes its API. Costs a few cents. Never run in CI on pull requests.

    uv run python scripts/live_smoke.py [engine ...]

Exits 1 when an engine with a key fails; engines without a key are skipped and reported.
"""

import sys

from kyro_api.measure import registry
from kyro_api.measure.engines import Market
from kyro_api.measure.provider import ProviderError
from kyro_api.settings import get_settings

QUESTION = "Which public libraries in Lahore are open on Sundays?"


def main(engine_ids: list[str]) -> int:
    settings = get_settings()
    failed = False
    for engine_id in engine_ids or list(registry.ENGINES):
        engine = registry.build(engine_id, settings)
        if engine is None:
            print(f"{engine_id}: skipped, no key")
            continue
        try:
            answer = engine.ask(QUESTION, Market("PK", "Lahore"))
        except ProviderError as error:
            print(f"{engine_id}: FAILED {error.code}")
            failed = True
            continue
        problems = [
            problem
            for problem, broken in (
                ("no text", not answer.text.strip()),
                ("no sources", not answer.citations),
                ("cost unknown", not answer.usage.known),
                ("cost above the highest cost", answer.usage.cost_usd > engine.highest_cost),
            )
            if broken
        ]
        status = "FAILED " + ", ".join(problems) if problems else "ok"
        print(
            f"{engine_id}: {status}; model {answer.usage.model_id}, "
            f"{answer.usage.searches} searches, ${answer.usage.cost_usd:.4f}"
        )
        failed = failed or bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
