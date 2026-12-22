"""W-01: which held-out verdict method stays honest on small, real-looking panels?

A change to one page is measured on the questions that page answers (the changed group). Similar
pages left unchanged give the held-out group. Every week each question is asked once on each
engine in the plan (the first run; re-runs are left out, D-044). Algorithm 10 compares the change
in mention rate of the changed group with that of the held-out group.

The simulated answers have the structure seen in real probe data (W-02, D-044):

- most questions are almost never or almost always named, a few are uncertain;
- the same question tends to get the same answer week after week;
- each engine moves on its own from week to week (shared by both groups);
- an engine model change shifts every question, but not by the same amount: some questions gain,
  some lose. This is the drift that a held-out group of *other* questions cannot cancel exactly.

Five methods are compared, each giving a 95% band on the net change and the verdict Helped (band
above zero), Lower (band below zero) or Unclear:

- A: Algorithm 10 as written: pooled probe counts, a normal (Wald) band, every probe independent.
- B: Bayesian beta-binomial: Jeffreys posteriors on the four pooled counts, a credible interval.
- C: regression with week fixed effects, clustered by question. On a balanced panel this is the
  difference of question-level changes with a Welch t band (week x engine effects cancel).
- D: permutation test on question-level changes (questions re-labelled between the groups).
- E: C, with each question on each engine counted as its own unit (more units, more power, but
  the engines of one question share that question's drift).
- F: C, never with a smaller standard error than A's (and then with the fewest degrees of
  freedom), so that a panel where every question moved by the same amount is not over-trusted.
- G: the wider of C's band and Algorithm 10's normal band (a pooled count of 0 or all counted as
  (k + 1) / (n + 2)), and Helped only when the changed questions' own rate rose. This is the
  shipped method: the simulation calls `kyro_api.verdict.decide` itself (D-070).

With T changes tested at once every method widens its band to 1 - 0.05 / T (Bonferroni), so the
verdicts and the bands always agree.

Reported per scenario: the false verdict rate when nothing changed (target at most 0.05: Helped
or Lower when the change did nothing) and the power when the change did something.

Usage: uv run python eval/w01_verdict.py   (writes eval/reports/w01_verdict.md; no API is called)
"""

from __future__ import annotations

import functools
import itertools
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from kyro_api.verdict import Question, decide, t_quantile

SEED = 20261222
TRIALS = 2_000
ALPHA = 0.05
ENGINES = 3
WEEKS_BEFORE = 4
PERMUTATIONS = 2_000  # Random relabellings when there are more possible ones than this.


@dataclass(frozen=True)
class Scenario:
    name: str
    changed: int  # Questions answered by the changed page.
    held: int  # Questions answered by the held-out pages.
    weeks_after: int
    effect: float = 0.0  # Logit shift of the changed questions after the change.
    model_change: float = 0.0  # Spread (logit sd) of each question's response to a new model.
    tests: int = 1  # Changes tested at once (all with the same effect).
    drift: float = 0.25  # Chance that a question on an engine shifts for good during the test.
    shared_drift: bool = False  # The shift hits every engine of the question at once.
    noise: float = 0.5  # Week-to-week answer noise (logit sd): lower means more persistent.
    spread: float = 2.5  # Spread of question baselines (logit sd): lower means more uncertain.
    weeks_before: int = WEEKS_BEFORE  # A new customer may have only one week before the change.


SCENARIOS = [
    Scenario("small, equal (3 v 3)", 3, 3, 3),
    Scenario("small, unequal (2 v 8)", 2, 8, 3),
    Scenario("medium (6 v 6)", 6, 6, 3),
    Scenario("medium, 6 weeks after (6 v 6)", 6, 6, 6),
    Scenario("large (10 v 10)", 10, 10, 6),
    Scenario("model change (6 v 6)", 6, 6, 3, model_change=1.0),
    Scenario("model change, unequal (3 v 10)", 3, 10, 6, model_change=1.0),
    Scenario("5 changes at once (6 v 6 each)", 6, 6, 3, tests=5),
    Scenario("stable answers, no drift (6 v 6)", 6, 6, 3, drift=0.0),
    Scenario("heavy drift (6 v 6)", 6, 6, 3, drift=0.5),
    Scenario("drift on all engines at once (6 v 6)", 6, 6, 3, drift=0.4, shared_drift=True),
    Scenario(
        "persistent answers, drift on all engines (4 v 8)",
        4,
        8,
        4,
        drift=0.4,
        shared_drift=True,
        noise=0.2,
    ),
    Scenario(
        "persistent answers, drift on all engines (3 v 3)",
        3,
        3,
        3,
        drift=0.5,
        shared_drift=True,
        noise=0.2,
    ),
    Scenario(
        "persistent answers, drift on all engines (2 v 4)",
        2,
        4,
        3,
        drift=0.5,
        shared_drift=True,
        noise=0.2,
    ),
    Scenario(
        "uncertain questions, drift on all engines (3 v 3)",
        3,
        3,
        3,
        drift=0.5,
        shared_drift=True,
        spread=0.5,
    ),
    Scenario(
        "uncertain questions, drift on all engines (6 v 6)",
        6,
        6,
        3,
        drift=0.5,
        shared_drift=True,
        spread=0.5,
    ),
    Scenario(
        "uncertain questions, drift on all engines (10 v 10)",
        10,
        10,
        4,
        drift=0.5,
        shared_drift=True,
        spread=0.5,
    ),
    Scenario("one week before (3 v 3)", 3, 3, 3, weeks_before=1),
    Scenario("one week before (6 v 6)", 6, 6, 3, weeks_before=1),
    Scenario(
        "one week before, uncertain, drift on all engines (6 v 6)",
        6,
        6,
        3,
        drift=0.5,
        shared_drift=True,
        spread=0.5,
        weeks_before=1,
    ),
    Scenario(
        "persistent answers, drift on all engines (10 v 10)",
        10,
        10,
        4,
        drift=0.4,
        shared_drift=True,
        noise=0.2,
    ),
]
EFFECT = 2.0  # About 15% to 55% for a typical uncertain question.


def _logistic(x: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-x))


def simulate(s: Scenario, effect: float, rng: np.random.Generator) -> tuple[np.ndarray, ...]:
    """Answers (1 named, 0 not) shaped [question, engine, week] for both groups."""
    weeks = s.weeks_before + s.weeks_after
    q = s.changed + s.held
    # Question baselines: mostly far from 50% (never or always named), a few uncertain.
    centre = -1.5 if s.spread > 1 else 0.0
    base = rng.normal(centre, s.spread, size=(q, 1, 1)) + rng.normal(0, 0.7, (q, ENGINES, 1))
    # Engine-by-week movement shared by every question, and per-answer week noise.
    shared = rng.normal(0, 0.4, size=(1, ENGINES, weeks))
    noise = rng.normal(0, s.noise, size=(q, ENGINES, weeks))
    logit = base + shared + noise
    if s.drift:
        # Some questions change for good on some engine at some week (a new source is found or
        # lost), in either group and in no relation to the change under test.
        shape = (q, 1) if s.shared_drift else (q, ENGINES)
        drifting = np.broadcast_to(rng.random(shape) < s.drift, (q, ENGINES))
        start = np.broadcast_to(rng.integers(1, weeks, size=shape), (q, ENGINES))
        size = np.broadcast_to(rng.normal(0, 2.0, size=shape), (q, ENGINES))
        later = np.arange(weeks)[None, None, :] >= start[:, :, None]
        logit += np.where(drifting[:, :, None] & later, size[:, :, None], 0.0)
    after = np.arange(weeks) >= s.weeks_before
    if s.model_change:
        # One engine changes model in the first week after: a common shift plus a different
        # response per question (the drift held-out questions cannot cancel exactly).
        engine = int(rng.integers(ENGINES))
        response = rng.normal(0.5, s.model_change, size=q)
        logit[:, engine, after] += response[:, None]
    logit[: s.changed, :, after] += effect
    named = rng.random(logit.shape) < _logistic(logit)
    return named[: s.changed], named[s.changed :], after


def _split(group: np.ndarray, after: np.ndarray) -> tuple[int, int, int, int]:
    before_part, after_part = group[:, :, ~after], group[:, :, after]
    return int(before_part.sum()), before_part.size, int(after_part.sum()), after_part.size


def method_a(c: np.ndarray, h: np.ndarray, after: np.ndarray, level: float) -> tuple[float, ...]:
    k1, n1, k2, n2 = _split(c, after)
    h1, m1, h2, m2 = _split(h, after)
    p = [k1 / n1, k2 / n2, h1 / m1, h2 / m2]
    net = (p[1] - p[0]) - (p[3] - p[2])
    se = math.sqrt(sum(x * (1 - x) / n for x, n in zip(p, (n1, n2, m1, m2), strict=True)))
    z = _z(level)
    return net, net - z * se, net + z * se


def _z(level: float) -> float:
    from statistics import NormalDist

    return NormalDist().inv_cdf(1 - (1 - level) / 2)


def method_b(
    c: np.ndarray, h: np.ndarray, after: np.ndarray, level: float, rng: np.random.Generator
) -> tuple[float, ...]:
    k1, n1, k2, n2 = _split(c, after)
    h1, m1, h2, m2 = _split(h, after)
    draws = 4_000

    def post(k: int, n: int) -> np.ndarray:
        return rng.beta(k + 0.5, n - k + 0.5, size=draws)

    net = (post(k2, n2) - post(k1, n1)) - (post(h2, m2) - post(h1, m1))
    tail = (1 - level) / 2
    return float(np.median(net)), float(np.quantile(net, tail)), float(np.quantile(net, 1 - tail))


def _changes(group: np.ndarray, after: np.ndarray, per_engine: bool) -> np.ndarray:
    """Each unit's mean answer after minus before (a unit is a question, or a question on one
    engine)."""
    if per_engine:
        units = group.reshape(-1, 1, group.shape[2])
    else:
        units = group
    return units[:, :, after].mean(axis=(1, 2)) - units[:, :, ~after].mean(axis=(1, 2))


def method_c(
    c: np.ndarray, h: np.ndarray, after: np.ndarray, level: float, per_engine: bool = False
) -> tuple[float, ...]:
    dc, dh = _changes(c, after, per_engine), _changes(h, after, per_engine)
    if len(dc) < 2 or len(dh) < 2:
        return 0.0, -1.0, 1.0
    vc, vh = dc.var(ddof=1) / len(dc), dh.var(ddof=1) / len(dh)
    net = float(dc.mean() - dh.mean())
    se = math.sqrt(vc + vh)
    if se == 0:
        return net, -1.0, 1.0  # No spread at all: too little information for a band.
    df = (vc + vh) ** 2 / (vc**2 / (len(dc) - 1) + vh**2 / (len(dh) - 1))
    t = _t(1 - (1 - level) / 2, round(df, 2))
    return net, net - t * se, net + t * se


def method_f(c: np.ndarray, h: np.ndarray, after: np.ndarray, level: float) -> tuple[float, ...]:
    """C, with Algorithm 10's pooled standard error as a floor: never more confident than
    treating every probe as independent, even when every question moved by the same amount."""
    dc, dh = _changes(c, after, False), _changes(h, after, False)
    if len(dc) < 2 or len(dh) < 2:
        return 0.0, -1.0, 1.0
    vc, vh = dc.var(ddof=1) / len(dc), dh.var(ddof=1) / len(dh)
    net = float(dc.mean() - dh.mean())
    k1, n1, k2, n2 = _split(c, after)
    h1, m1, h2, m2 = _split(h, after)
    p = [k1 / n1, k2 / n2, h1 / m1, h2 / m2]
    floor = math.sqrt(sum(x * (1 - x) / n for x, n in zip(p, (n1, n2, m1, m2), strict=True)))
    se = math.sqrt(vc + vh)
    if se >= floor and se > 0:
        df = (vc + vh) ** 2 / (vc**2 / (len(dc) - 1) + vh**2 / (len(dh) - 1))
    else:
        se, df = floor, min(len(dc), len(dh)) - 1
    if se == 0:
        return net, -1.0, 1.0
    t = _t(1 - (1 - level) / 2, round(df, 2))
    return net, net - t * se, net + t * se


def questions(group: np.ndarray, after: np.ndarray) -> list[Question]:
    """One group's answers as the shipped code receives them: per question, over every engine."""
    return [
        Question(
            before_named=int(q[:, ~after].sum()), before_total=q[:, ~after].size,
            after_named=int(q[:, after].sum()), after_total=q[:, after].size,
        )
        for q in group
    ]  # fmt: skip


def method_g(c: np.ndarray, h: np.ndarray, after: np.ndarray, tests: int) -> tuple[float, ...]:
    """The shipped method (`kyro_api.verdict.decide`, D-070)."""
    r = decide(questions(c, after), questions(h, after), snapshots=int(after.sum()), tests=tests)
    if r.low is None or r.high is None:
        return 0.0, -1.0, 1.0
    return r.net or 0.0, r.low, r.high


@functools.lru_cache(maxsize=100_000)
def _t(p: float, df: float) -> float:
    return t_quantile(p, df)


def method_d(
    c: np.ndarray, h: np.ndarray, after: np.ndarray, level: float, rng: np.random.Generator
) -> tuple[float, ...]:
    """Two-sided permutation p-value; the verdict is read from it (band = sign when p < alpha)."""
    dc, dh = _changes(c, after, False), _changes(h, after, False)
    pooled = np.concatenate([dc, dh])
    n, k = len(pooled), len(dc)
    observed = dc.mean() - dh.mean()
    masks = _masks(n, k, rng)
    stats = masks @ pooled / k - (~masks) @ pooled / (n - k)
    p = float(np.mean(np.abs(stats) >= abs(observed) - 1e-12))
    if p < 1 - level:
        return float(observed), (0.01 if observed > 0 else -1.0), (1.0 if observed > 0 else -0.01)
    return float(observed), -1.0, 1.0


_MASKS: dict[tuple[int, int], np.ndarray] = {}


def _masks(n: int, k: int, rng: np.random.Generator) -> np.ndarray:
    """Every way to choose which k of n questions are "changed", or a random sample of them."""
    if math.comb(n, k) > PERMUTATIONS:
        ranks = np.argsort(np.argsort(rng.random((PERMUTATIONS, n)), axis=1), axis=1)
        return ranks < k
    if (n, k) not in _MASKS:
        rows = [np.isin(np.arange(n), idx) for idx in itertools.combinations(range(n), k)]
        _MASKS[n, k] = np.array(rows)
    return _MASKS[n, k]


def verdict(low: float, high: float) -> str:
    return "Helped" if low > 0 else "Lower" if high < 0 else "Unclear"


METHODS = ["A", "B", "C", "D", "E", "F", "G"]


def run(s: Scenario, effect: float, rng: np.random.Generator) -> dict[str, float]:
    level = 1 - ALPHA / s.tests
    wrong = dict.fromkeys(METHODS, 0)
    helped = dict.fromkeys(METHODS, 0)
    for _ in range(TRIALS):
        any_wrong = dict.fromkeys(METHODS, False)
        for _ in range(s.tests):
            c, h, after = simulate(s, effect, rng)
            results = {
                "A": method_a(c, h, after, level),
                "B": method_b(c, h, after, level, rng),
                "C": method_c(c, h, after, level),
                "D": method_d(c, h, after, level, rng),
                "E": method_c(c, h, after, level, per_engine=True),
                "F": method_f(c, h, after, level),
                "G": method_g(c, h, after, s.tests),
            }
            for name, (_, low, high) in results.items():
                v = verdict(low, high)
                if effect == 0 and v != "Unclear":
                    any_wrong[name] = True
                if effect > 0 and v == "Lower":
                    any_wrong[name] = True
                helped[name] += v == "Helped"
        for name in METHODS:
            wrong[name] += any_wrong[name]
    tests = TRIALS * s.tests
    out = {f"wrong_{m}": wrong[m] / TRIALS for m in METHODS}
    out |= {f"helped_{m}": helped[m] / tests for m in METHODS}
    return out


def main() -> None:
    rng = np.random.default_rng(SEED)
    names = {
        "A": "A: Algorithm 10 (Wald, pooled probes)",
        "B": "B: beta-binomial (pooled probes)",
        "C": "C: week effects, clustered by question (Welch t)",
        "D": "D: permutation over questions",
        "E": "E: C with question x engine units",
        "F": "F: C with Algorithm 10's error as a floor",
        "G": "G: wider of C and Algorithm 10 (shipped)",
    }
    header = "| Scenario | " + " | ".join(names[m] for m in METHODS) + " |"
    rule = "|---|" + "---|" * len(METHODS)
    null_lines, power_lines = [header, rule], [header, rule]
    for s in SCENARIOS:
        null = run(s, 0.0, rng)
        null_lines.append(
            f"| {s.name} | " + " | ".join(f"{null['wrong_' + m]:.3f}" for m in METHODS) + " |"
        )
        print(null_lines[-1])
        power = run(s, EFFECT, rng)
        power_lines.append(
            f"| {s.name} | " + " | ".join(f"{power['helped_' + m]:.3f}" for m in METHODS) + " |"
        )
        print(power_lines[-1])
    lines = [
        "# W-01: honesty and power of the held-out verdict",
        "",
        f"Generated by `eval/w01_verdict.py` (seed {SEED}, {TRIALS} simulated tests per "
        f"scenario, {ENGINES} engines, {WEEKS_BEFORE} weeks before the change unless the "
        "scenario says otherwise, one first run per question, engine and week). See the "
        "module docstring for the simulated answers.",
        "",
        "## False verdicts when the change did nothing",
        "",
        "Share of simulated tests called Helped or Lower although the change had no effect. With "
        "several changes at once, the share of accounts with at least one false verdict. Target: "
        f"at most {ALPHA}.",
        "",
        *null_lines,
        "",
        f"## Power when the change did something (logit +{EFFECT})",
        "",
        "Share of changed pages called Helped when the change did raise the mention rate.",
        "",
        *power_lines,
        "",
    ]
    path = Path(__file__).parent / "reports" / "w01_verdict.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"written to {path}")


if __name__ == "__main__":
    main()
