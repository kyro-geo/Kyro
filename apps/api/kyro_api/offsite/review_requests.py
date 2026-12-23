"""Review-request drafts and their live checks (FR-7.2, BR-15, BR-38, BR-39, FT-42, D-090).

The owner sends the message to real customers; Kyro never sends it. The message asks for an
honest review, offers nothing in return, and leaves the review link to the owner.
"""

import re
from collections.abc import Sequence
from urllib.parse import urlsplit

from kyro_api.improve.pack import Evidence
from kyro_api.offsite.drafting import (
    BrandFacts,
    Check,
    Language,
    _folded,
    listing_checks,
)
from kyro_api.offsite.sources import domain_of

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
    r"(?i)\b(?:discounts?|gifts?|vouchers?|coupons?|cash ?backs?|rewards?|prizes?|free|"
    r"complimentary|in exchange|in return|off your next|chance to win|win (?:a|an)\b|"
    r"lucky draw|draw|giveaway|(?:we(?:'ll| will)|i(?:'ll| will)) pay you|"
    r"inaam|tohfa|riayat|muft|qur(?:r)?a andazi)\b|"
    r"(?:\d+ ?(?:%|percent|per cent)|rs\.? ?\d[\d,]*|\$ ?\d+) ?off\b|% ?off\b|"
    "\u062a\u062d\u0641\u06c1|\u0627\u0646\u0639\u0627\u0645|\u0631\u0639\u0627\u06cc\u062a|"
    "\u0645\u0641\u062a|\u0642\u0631\u0639\u06c1 \u0627\u0646\u062f\u0627\u0632\u06cc"
)
_ONLY_GOOD = re.compile(
    r"(?i)\b(?:5|five)[ -]?stars?\b|\brate us (?:5|five)\b|"
    r"\b(?:positive|good|great|glowing|excellent) (?:review|rating|feedback)s?\b|"
    r"\bach+h?a (?:review|rating|feedback)\b|"
    "(?:5|\u06f5) ?\u0633\u062a\u0627\u0631\u06d2|"
    "\u0627\u0686\u06be\u0627 \u0631\u06cc\u0648\u06cc\u0648"
)
_URL = re.compile(r"(?i)https?://\S+")
# "Hello Ali," : the customer's name, up to the comma, is the owner's to write.
_GREETING_NAME = re.compile(
    r"(?im)^(\s*(?:hello|hi|dear|assalam o alaikum|salam|"
    "\u0627\u0644\u0633\u0644\u0627\u0645 \u0639\u0644\u06cc\u06a9\u0645"
    r")\s+)([^\s,\u060c]+(?:\s[^\s,\u060c]+){0,2})(\s*[,\u060c])"
)


def on_platform(url: str, platform_domains: Sequence[str]) -> bool:
    """True when the address is on the platform itself: the same host or a subdomain of it,
    and under its path when the entry has one ("google.com/maps")."""
    host = domain_of(url)
    path = urlsplit(url).path.lower() or "/"
    for entry in platform_domains:
        domain, _, prefix = entry.lower().partition("/")
        if (host == domain or host.endswith(f".{domain}")) and path.startswith(f"/{prefix}"):
            return True
    return False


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
    own = [u for u in _URL.findall(body) if on_platform(u, platform_domains)]
    # The customer's name in the greeting is not a claim; the rest of that line is checked.
    checked = _GREETING_NAME.sub(lambda m: m.group(1) + m.group(3), body, count=1)
    if "[ADD CUSTOMER NAME]" in body:
        checked = body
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
