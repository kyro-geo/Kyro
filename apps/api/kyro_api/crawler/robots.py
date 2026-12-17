"""robots.txt under Kyro's own name (FR-1.9, BR-4), following RFC 9309.

The SRS names Python's urllib.robotparser. It does not understand `*` and `$` inside a path, so it
would request pages that the owner has closed (D-029).
"""

from dataclasses import dataclass, field
from urllib.parse import urlsplit

from protego import Protego

from kyro_api.crawler.network import USER_AGENT_TOKEN, Fetcher, FetchError

MAX_ROBOTS_BYTES = 500_000

# They decide whether an assistant can find and quote a page when it answers.
SEARCH_BOTS = ("OAI-SearchBot", "PerplexityBot", "Claude-SearchBot", "Googlebot")


def origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


@dataclass(frozen=True)
class Rules:
    """`reachable` is false when the file could not be read. Then only the home page is read."""

    reachable: bool
    parser: Protego | None

    def allows(self, url: str, agent: str = USER_AGENT_TOKEN) -> bool:
        return self.parser is None or bool(self.parser.can_fetch(url, agent))

    @property
    def delay(self) -> float:
        return float(self.parser.crawl_delay(USER_AGENT_TOKEN) or 0) if self.parser else 0.0


@dataclass
class Robots:
    """Reads each site's file once."""

    fetcher: Fetcher
    _rules: dict[str, Rules] = field(default_factory=dict)

    def rules(self, url: str) -> Rules:
        site = origin(url)
        if site not in self._rules:
            self._rules[site] = self._read(site)
        return self._rules[site]

    def _read(self, site: str) -> Rules:
        try:
            page = self.fetcher.get(f"{site}/robots.txt", max_bytes=MAX_ROBOTS_BYTES)
        except FetchError:
            return Rules(reachable=False, parser=None)
        if page.status >= 500 or page.status == 429:
            return Rules(reachable=False, parser=None)
        if page.status != 200:
            return Rules(reachable=True, parser=None)
        text = page.body.decode("utf-8-sig", errors="replace")
        return Rules(reachable=True, parser=Protego.parse(text))
