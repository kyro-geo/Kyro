"""Review-request drafts and their live checks (FR-7.2, BR-15, BR-38, BR-39, FT-42, D-090).

The owner sends the message to real customers; Kyro never sends it. The message asks for an
honest review, offers nothing in return, and leaves the review link to the owner.
"""

import re
from collections.abc import Sequence

from kyro_api.improve.pack import Evidence
from kyro_api.offsite.drafting import (
    BrandFacts,
    Check,
    Language,
    _folded,
    listing_checks,
)

LINK_PLACEHOLDER = "[ADD REVIEW LINK]"

_TEMPLATE = {
    "en": (
        "Hello [ADD CUSTOMER NAME],\n\n"
        "Thank you for choosing {name}. If you have a minute, would you share an honest review "
        "of your experience on {platform}? Good or bad, it helps other people decide.\n\n"
        "{link}\n\nThank you,\n{name}"
    ),
    "ur-Latn": (
        "Assalam o Alaikum [ADD CUSTOMER NAME],\n\n"
        "{name} ko chunne ka shukriya. Agar waqt ho to {platform} par apne tajurbe ka sachcha "
        "review likh dein. Achha ho ya bura, is se doosron ko faisla karne mein madad milti "
        "hai.\n\n{link}\n\nShukriya,\n{name}"
    ),
    "ur": (
        "\u0627\u0644\u0633\u0644\u0627\u0645 \u0639\u0644\u06cc\u06a9\u0645 [ADD CUSTOMER NAME]"
        "\u060c\n\n{name} \u06a9\u0648 \u0645\u0646\u062a\u062e\u0628 \u06a9\u0631\u0646\u06d2 "
        "\u06a9\u0627 \u0634\u06a9\u0631\u06cc\u06c1\u06d4 \u0627\u06af\u0631 \u0648\u0642\u062a "
        "\u06c1\u0648 \u062a\u0648 {platform} \u067e\u0631 \u0627\u067e\u0646\u06d2 \u062a\u062c"
        "\u0631\u0628\u06d2 \u06a9\u0627 \u0633\u0686\u0627 \u0631\u06cc\u0648\u06cc\u0648 "
        "\u0644\u06a9\u06be \u062f\u06cc\u06ba\u06d4\n\n{link}\n\n\u0634\u06a9\u0631\u06cc\u06c1"
        "\u060c\n{name}"
    ),
}

# BR-39: nothing in exchange for a review, and no asking for a good one.
_INCENTIVE = re.compile(
    r"(?i)\b(?:discount|gift|voucher|coupon|cash ?back|reward|prize|free (?:service|session|"
    r"consultation|month|gift|item)|in exchange|in return|% ?off|off your next|"
    r"inaam|tohfa|riayat|muft)\b|\d+ ?% ?off|"
    "\u062a\u062d\u0641\u06c1|\u0627\u0646\u0639\u0627\u0645|\u0631\u0639\u0627\u06cc\u062a|"
    "\u0645\u0641\u062a"
)
_ONLY_GOOD = re.compile(
    r"(?i)\b(?:5|five)[ -]?stars?\b|\b(?:positive|good|great|glowing) (?:review|rating)s?\b|"
    r"\bachha review\b"
)
_URL = re.compile(r"(?i)https?://\S+")
_GREETING = re.compile(
    r"(?i)^\s*(?:hello|hi|dear|assalam o alaikum|salam|"
    r"\u0627\u0644\u0633\u0644\u0627\u0645)"
    r"\b[^\n]{0,60}$"
)


def request(brand: BrandFacts, platform: str, language: Language) -> str:
    return _TEMPLATE[language].format(name=brand.name, platform=platform, link=LINK_PLACEHOLDER)


def request_checks(
    body: str,
    evidence: Sequence[Evidence],
    brand: BrandFacts,
    platform: str,
    platform_domains: Sequence[str],
) -> list[Check]:
    """FT-42. The review link the owner pastes is the one link allowed: it is on the platform."""
    own = [u for u in _URL.findall(body) if any(d in u.lower() for d in platform_domains)]
    # The greeting names the customer the owner writes to: that name is not a claim.
    lines = body.strip().split("\n", 1)
    greeting = _GREETING.match(lines[0])
    checked = lines[1] if greeting and len(lines) > 1 else ("" if greeting else body)
    for url in own:
        checked = checked.replace(url, " ")
    facts, claims, placeholders = listing_checks(checked, evidence, brand, [platform, *_FIXED])
    folded = _folded(body)
    offered = sorted({m.group(0).lower() for m in _INCENTIVE.finditer(folded)})
    asked = sorted({m.group(0).lower() for m in _ONLY_GOOD.finditer(folded)})
    return [
        facts,
        claims,
        placeholders,
        Check("incentive", "Nothing offered in return (no discounts or gifts)", not offered,
              ", ".join(offered) or None),
        Check("honest", "Asks for an honest review, not a good one", not asked,
              ", ".join(asked) or None),
    ]  # fmt: skip


_FIXED = tuple(sorted({w for t in _TEMPLATE.values() for w in re.findall(r"\b[A-Z][a-z]+\b", t)}))
