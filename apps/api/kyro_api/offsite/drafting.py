"""Off-Site drafts and their live checks (FR-7.1, FR-7.2, FR-7.4, FR-7.8, BR-25, BR-38, BR-39,
FT-71, FT-89, D-090).

Drafts are built by code, not by a model: the brand's own details, evidence items picked by the
words they share with the target, fixed sentences, and typed placeholders such as `[ADD PHONE]`
for what Kyro does not know. The same checks run on the first draft and on every edit the owner
makes. A check only reports: it never changes the owner's text.

Kyro never sends, posts or submits a draft (BR-38). Nothing here makes a network request.
"""

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from kyro_api.improve.factguard import Edit, Source, validate
from kyro_api.improve.pack import Evidence
from kyro_api.text import fold

Kind = Literal["listing", "outreach", "reddit_reply", "review_request"]
Language = Literal["en", "ur-Latn", "ur"]
DRAFTS_VERSION = "2026-12-1"
MAX_BODY = 4_000  # Characters the owner may keep in one draft.
MAX_FACTS = 2  # Evidence sentences in one draft.
MAX_FACT_CHARS = 300

# FR-7.1: claims a listing may not make without proof. Matched on folded text (`_folded`), so
# accents and look-alike letters do not hide them.
_UNSUPPORTED = re.compile(
    r"(?<![\w#])(?:#\s?1|no\.?\s?1|number\s?(?:1|one))(?!\d)|\b(?:best|top|top[- ]rated|"
    r"leading|award[- ]winning|awards?|guaranteed?|guarantees|unbeatable|cheapest|premier|"
    r"most trusted|finest|unmatched|world[- ]class)\b",
    re.IGNORECASE,
)
# Cyrillic and Greek letters that look like Latin ones.
_LOOK_ALIKE = str.maketrans(
    "\u0430\u0435\u043e\u0440\u0441\u0443\u0445\u0456\u0458\u0455\u0501"
    "\u051b\u051d\u0410\u0412\u0415\u041a\u041c\u041d\u041e\u0420\u0421"
    "\u0422\u0425\u0406\u0408\u0405\u03bf\u039f\u0391\u0392\u0395\u0396"
    "\u0397\u0399\u039a\u039c\u039d\u03a1\u03a4\u03a5\u03a7",
    "aeopcyxijsdqwABEKMHOPCTXIJSoOABEZHIKMNPTYX",
)
PLACEHOLDER = re.compile(r"\[ADD [A-Z ]+\]")
# Words of the fixed sentences that the fact guard must not read as unknown names.
_TEMPLATE_WORDS = (
    "Business name", "Category", "City", "Country", "Description", "Phone", "Website", "Address",
    "Hello", "Contact", "Thank", "Thanks", "Disclosure", "Link", "Assalam", "Alaikum",
)  # fmt: skip
_STOP = {"the", "and", "for", "with", "from", "that", "this", "your", "you", "are", "what",
         "how", "who", "which", "best", "in", "of", "a", "an", "to", "is", "do", "does", "my",
         "ka", "ki", "ke", "mein", "hai", "kya", "kaun"}  # fmt: skip


@dataclass(frozen=True)
class BrandFacts:
    name: str
    category: str
    city: str | None
    country: str | None
    domain: str

    @property
    def names(self) -> list[str]:
        return [n for n in (self.name, self.category, self.city or "", self.country or "",
                            self.domain) if n]  # fmt: skip


@dataclass(frozen=True)
class Check:
    id: str
    label: str
    passed: bool
    detail: str | None = None


def _folded(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.translate(_LOOK_ALIKE))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def without_names(text: str, names: Iterable[str]) -> str:
    """`text` with each of `names` taken out, so a check never allows another business."""
    for name in names:
        if len(name) >= 3:
            text = re.sub(re.escape(name), " ", text, flags=re.IGNORECASE)
    return " ".join(text.split())


def _words(text: str) -> set[str]:
    return {w.removesuffix("s") for w in fold(text).split() if w not in _STOP and len(w) > 2}


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?\u06d4])\s+|\n+", text) if s.strip()]


def pick_facts(evidence: Sequence[Evidence], about: Iterable[str]) -> list[str]:
    """The evidence sentences that share the most words with `about`, owner-provided first on a
    tie. A sentence with nothing in common is not used: a draft says less rather than something
    off the point."""
    wanted = set().union(*(_words(a) for a in about)) if about else set()
    scored = []
    for order, item in enumerate(evidence):
        for sentence in _sentences(item.text):
            if len(sentence) > MAX_FACT_CHARS or len(sentence) < 20:
                continue
            shared = len(_words(sentence) & wanted)
            if shared:
                scored.append((-shared, item.source != "user", order, sentence))
    picked: list[str] = []
    for *_, sentence in sorted(scored):
        if sentence not in picked:
            picked.append(sentence)
        if len(picked) == MAX_FACTS:
            break
    return picked


def listing(brand: BrandFacts, facts: Sequence[str]) -> str:
    place = ", ".join(p for p in (brand.city, brand.country) if p)
    description = " ".join(facts) or "[ADD SHORT DESCRIPTION]"
    return "\n".join([
        f"Business name: {brand.name}",
        f"Category: {brand.category or '[ADD CATEGORY]'}",
        f"City: {place or '[ADD CITY]'}",
        f"Description: {description}",
        "Address: [ADD ADDRESS]",
        "Phone: [ADD PHONE]",
        f"Website: https://{brand.domain}",
    ])  # fmt: skip


def outreach(brand: BrandFacts, facts: Sequence[str], question: str | None) -> str:
    where = f" in {brand.city}" if brand.city else ""
    # No quotation marks: the fact guard reads a quotation as a claim the evidence must hold.
    about = f" of {question}" if question else ""
    lines = [f"Hello, I am writing from {brand.name}{where}."]
    if facts:
        lines.append(" ".join(facts))
    lines.append(
        f"If you update your coverage{about}, we would be glad to give accurate details about "
        f"{brand.name}."
    )
    lines.append("Contact: [ADD CONTACT NAME AND EMAIL]")
    return "\n\n".join(lines)


_POSSESSIVE = re.compile(r"(\w)['\u2019]s\b")
# Said once, after the guard's reasons: a fact the owner types in must be in the evidence first.
ADD_TO_EVIDENCE = "Add new facts, such as your phone or address, to your evidence list first."


def fact_check(
    body: str, evidence: Sequence[Evidence], brand: BrandFacts, names: Sequence[str] = ()
) -> Check:
    """BR-25: every number, quotation, name and contact detail must be in the evidence. Each
    paragraph is checked as new text, the way the fact guard checks an added block. `names` are
    words the draft may also use, such as the target question without any competitor's name."""
    sources = [Source(e.text, e.id) for e in evidence] + [Source(f"https://{brand.domain}")]
    allowed = [*brand.names, *_TEMPLATE_WORDS, *names]
    problems: list[str] = []
    for block in re.split(r"\n\s*\n|\n", PLACEHOLDER.sub(" ", body)):
        if not fold(block):
            continue
        # "Pakistan's" is the name "Pakistan". Length is a check of its own.
        result = validate(Edit("", _POSSESSIVE.sub(r"\1", block)), sources, names=allowed,
                          reframed=True)  # fmt: skip
        problems += [
            r.removesuffix(" replaced.").replace(" replaced:", ":")
            for r in result.reasons
            if not r.startswith("It is too long")
        ]
    unique = list(dict.fromkeys(problems))
    detail = " ".join([*unique[:3], ADD_TO_EVIDENCE]) if unique else None
    return Check("facts", "Only facts from your evidence (numbers, quotes, names, links)",
                 not unique, detail)  # fmt: skip


def listing_checks(
    body: str, evidence: Sequence[Evidence], brand: BrandFacts, names: Sequence[str] = ()
) -> list[Check]:
    """FR-7.1, FT-71: no unsupported claims, no unfilled placeholders, facts from the evidence."""
    claims = sorted({m.group(0).lower() for m in _UNSUPPORTED.finditer(_folded(body))})
    left = len(PLACEHOLDER.findall(body))
    return [
        fact_check(body, evidence, brand, names),
        Check("claims", "No unsupported claims such as best, #1, award or guaranteed",
              not claims, ", ".join(claims) or None),
        Check("placeholders", "No placeholders left to fill", left == 0,
              f"{left} placeholder{'s' if left != 1 else ''} left" if left else None),
    ]  # fmt: skip


def ready(checks: Sequence[Check]) -> bool:
    return all(c.passed for c in checks)
