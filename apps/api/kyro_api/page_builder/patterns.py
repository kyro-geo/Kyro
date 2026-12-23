"""Repeating prompt patterns (FR-6.1, BR-34, BR-35, BR-41, FT-40, FT-68, D-101).

Two tracked prompts are aligned word by word. Where they differ in one or two places of one to
three words each, the words they share form a frame, such as "plumber in {city}". A frame that
three or more prompts fit is a pattern. Nothing here calls a model, and the list is computed from
the stored prompts each time it is read, so it is never out of date.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Literal

from kyro_api.crawler.detect import _CITIES
from kyro_api.text import fold

MIN_PROMPTS = 3  # FR-6.1: fewer than three similar prompts propose no pattern.
MAX_SLOTS = 2
MAX_SLOT_WORDS = 3
MIN_FIXED_WORDS = 2
HIGH_PROMPTS = 5  # High priority needs this many prompts and a measured low mention rate.
HIGH_BELOW_RATE = 0.5
SLOT = "\x00"  # Stands for a variable inside a frame; never in folded text.
_CITY_NAMES = frozenset(fold(city) for city in _CITIES)
_PLACE_WORDS = frozenset({"in", "near", "around", "at", "mein"})
_AUDIENCE_WORDS = frozenset({"for", "liye"})
Priority = Literal["high", "medium", "low"]


@dataclass(frozen=True)
class Prompt:
    id: str
    text: str


@dataclass
class Pattern:
    frame: tuple[str, ...]  # Fixed phrases, with SLOT where a variable stands.
    variables: list[str]
    values: dict[str, list[str]] = field(default_factory=dict)  # Prompt id: its values.
    prompts: list[Prompt] = field(default_factory=list)

    @property
    def name(self) -> str:
        names = iter(self.variables)
        return " ".join("{" + next(names) + "}" if part == SLOT else part for part in self.frame)

    @property
    def key(self) -> str:
        """Stable across reads: the task's dedupe key."""
        return "pattern:" + " ".join("{}" if part == SLOT else part for part in self.frame)

    @property
    def location(self) -> bool:
        return any(name in ("city", "area") for name in self.variables)

    @property
    def example(self) -> str:
        return self.prompts[0].text if self.prompts else ""


def words(text: str) -> list[str]:
    return fold(text).split()


def _frame(first: Sequence[str], second: Sequence[str]) -> tuple[str, ...] | None:
    """The fixed phrases two prompts share, or None when they differ in shape."""
    parts: list[str] = []
    matcher = SequenceMatcher(None, first, second, autojunk=False)
    for tag, a1, a2, b1, b2 in matcher.get_opcodes():
        if tag == "equal":
            parts.append(" ".join(first[a1:a2]))
        elif tag == "replace" and a2 - a1 <= MAX_SLOT_WORDS and b2 - b1 <= MAX_SLOT_WORDS:
            parts.append(SLOT)
        else:
            return None  # A word added or dropped: not the same frame.
    slots = parts.count(SLOT)
    fixed = sum(len(part.split()) for part in parts if part != SLOT)
    if not 1 <= slots <= MAX_SLOTS or fixed < max(MIN_FIXED_WORDS, slots):
        return None
    return tuple(parts)


def _matcher(frame: tuple[str, ...]) -> re.Pattern[str]:
    value = r"(\S+(?: \S+){0," + str(MAX_SLOT_WORDS - 1) + "})"
    return re.compile("^" + " ".join(value if part == SLOT else re.escape(part) for part in frame)
                      + "$")  # fmt: skip


def _name(frame: tuple[str, ...], index: int, values: Iterable[str], taken: set[str]) -> str:
    position = [i for i, part in enumerate(frame) if part == SLOT][index]
    before = frame[position - 1].split()[-1] if position > 0 else ""
    found = list(values)
    if found and sum(value in _CITY_NAMES for value in found) * 2 > len(found):
        name = "city"
    elif before in _PLACE_WORDS:
        name = "area"
    elif before in _AUDIENCE_WORDS:
        name = "audience"
    else:
        name = "service" if "service" not in taken else "topic"
    while name in taken:
        name += "2"
    taken.add(name)
    return name


def detect(prompts: Sequence[Prompt]) -> list[Pattern]:
    """Patterns with three or more prompts, the biggest first. A pattern whose prompts all fit a
    bigger one is left out."""
    folded = [(prompt, words(prompt.text)) for prompt in prompts]
    frames: set[tuple[str, ...]] = set()
    for i, (_, first) in enumerate(folded):
        for _, second in folded[i + 1 :]:
            if first != second and (frame := _frame(first, second)):
                frames.add(frame)
    found: list[Pattern] = []
    for frame in frames:
        matcher = _matcher(frame)
        values: dict[str, list[str]] = {}
        matching: list[Prompt] = []
        for prompt, tokens in folded:
            hit = matcher.match(" ".join(tokens))
            if hit and prompt.id not in values:
                values[prompt.id] = list(hit.groups())
                matching.append(prompt)
        # Different values each time: the same words twice are one prompt asked twice.
        if len({tuple(v) for v in values.values()}) < MIN_PROMPTS:
            continue
        taken: set[str] = set()
        slots = frame.count(SLOT)
        names = [_name(frame, i, (v[i] for v in values.values()), taken) for i in range(slots)]
        found.append(Pattern(frame, names, values, matching))
    found.sort(key=lambda p: (-len(p.prompts), p.frame.count(SLOT), p.name))
    kept: list[Pattern] = []
    for pattern in found:
        ids = set(pattern.values)
        if any(ids <= set(bigger.values) for bigger in kept):
            continue
        kept.append(pattern)
    return kept


def slugify(text: str) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", fold(text).encode("ascii", "ignore").decode()))


def covered(pattern: Pattern, paths: Iterable[str]) -> int:
    """How many of the pattern's value sets already have a page whose address carries every value
    as whole words and at least one fixed word of the pattern ("plumbers" counts for
    "plumber")."""
    known = [f"-{slugify(path)}-" for path in paths]
    fixed = [w for part in pattern.frame if part != SLOT for w in slugify(part).split("-")]
    fixed = [w for w in fixed if len(w) >= 3]
    count = 0
    for values in {tuple(v) for v in pattern.values.values()}:
        wanted = [f"-{slugify(value)}-" for value in values]
        if any(
            all(w != "--" and w in path for w in wanted) and any(f"-{w}" in path for w in fixed)
            for path in known
        ):
            count += 1
    return count


def priority(prompts: int, named: int | None, answers: int, existing: int, sets: int) -> Priority:
    """D-101. `named` of `answers` is the brand's own mentions in the last four weeks; None when
    nothing was measured. Without evidence a pattern is never above Medium (BR-35)."""
    if sets and existing * 2 > sets:
        return "low"
    low_rate = named is not None and answers > 0 and named < HIGH_BELOW_RATE * answers
    if prompts >= HIGH_PROMPTS and low_rate:
        return "high"
    return "medium"
