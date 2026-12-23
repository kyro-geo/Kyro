"""What kind of source a cited address is (FR-7.1, FR-7.3, D-090).

Only the address is read: the domain and the path of a citation that an engine returned. No page
is fetched. The lists are a design default kept here with a version: a source that matches none
of them is "other" and is not shown as a citation gap, because it may be a business, a
government page or anything else that a listing cannot fix.
"""

from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

SOURCES_VERSION = "2026-12-1"

Kind = Literal["reddit", "forum", "directory", "review", "media", "video", "other"]

# Reddit is matched only as data, to put its threads in the Reddit panel. Kyro never requests a
# Reddit address (BR-16, BR-39, D-012); tests/test_no_reddit_fetch.py checks the code for it.
REDDIT = ("reddit.com", "redd.it")
# Every host Reddit serves from, for the crawler's refusal (crawler/network.py): wider than the
# panel's list, because a media or short-link host is still Reddit.
REDDIT_HOSTS = (*REDDIT, "redditmedia.com", "redditstatic.com", "redditinc.com",
                "reddit.app.link", "reddit.map.fastly.net")  # fmt: skip
FORUMS = ("quora.com", "stackexchange.com", "stackoverflow.com", "pakwheels.com/forums")
VIDEO = ("youtube.com", "youtu.be", "vimeo.com", "tiktok.com", "dailymotion.com")
REVIEW = (
    "trustpilot.com", "tripadvisor.com", "yelp.com", "g.page", "maps.app.goo.gl",
    "google.com/maps", "google.com.pk/maps", "maps.google.com", "glassdoor.com",
    "sitejabber.com", "marham.pk", "oladoc.com",
)  # fmt: skip
DIRECTORY = (
    "yellowpages", "businesslist.pk", "pakbiz.com", "clutch.co", "goodfirms.co",
    "justdial.com", "crunchbase.com", "brownbook.net", "hotfrog", "cybo.com", "yably",
    "foursquare.com", "bing.com/maps", "linkedin.com/company", "zameen.com", "sehat.com.pk",
)  # fmt: skip
MEDIA = (
    "dawn.com", "tribune.com.pk", "thenews.com.pk", "brecorder.com", "geo.tv", "arynews.tv",
    "propakistani.pk", "techjuice.pk", "samaa.tv", "nation.com.pk", "forbes.com", "bbc.com",
    "bbc.co.uk", "reuters.com", "medium.com",
)  # fmt: skip
# Words in a domain or path that mark a directory or the news, when no list above matches.
_DIRECTORY_WORDS = ("directory", "listing", "listings", "businesses", "company-list")
_MEDIA_WORDS = ("news", "times", "tribune", "magazine", "gazette", "herald", "journal")
_OFFICIAL_ENDINGS = (".gov", ".gov.pk", ".edu", ".edu.pk", ".mil")


@dataclass(frozen=True)
class Cited:
    kind: Kind
    key: str  # Domain without "www."; for a Reddit thread its path.
    domain: str
    subreddit: str | None = None  # "r/lahore", for a Reddit thread only.


def domain_of(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    for prefix in ("www.", "m.", "old.", "new."):
        host = host.removeprefix(prefix)
    return host


def _under(domain: str, path: str, entries: tuple[str, ...]) -> bool:
    """`entries` hold a domain ("dawn.com") or a domain with a path ("google.com/maps"), or a
    word that must be part of the domain ("yellowpages")."""
    for entry in entries:
        host, _, prefix = entry.partition("/")
        if "." not in host:
            if host in domain:
                return True
            continue
        if (domain == host or domain.endswith(f".{host}")) and path.startswith(f"/{prefix}"):
            return True
    return False


def thread_path(url: str) -> tuple[str, str] | None:
    """('/r/lahore/comments/abc/title', 'r/lahore') for a Reddit thread, else None."""
    parts = [p for p in urlsplit(url).path.split("/") if p]
    if len(parts) >= 3 and parts[0].lower() == "r" and parts[2].lower() == "comments":
        return "/" + "/".join(parts[:5]), f"r/{parts[1]}"
    return None


def classify(url: str) -> Cited:
    domain = domain_of(url)
    path = urlsplit(url).path.lower() or "/"
    if _under(domain, path, REDDIT):
        thread = thread_path(url)
        if thread:
            return Cited("reddit", thread[0].lower(), domain, thread[1].lower())
        return Cited("forum", domain, domain)  # A subreddit's front page, not a thread.
    if _under(domain, path, FORUMS):
        return Cited("forum", domain, domain)
    for kind, entries in (("video", VIDEO), ("review", REVIEW), ("directory", DIRECTORY),
                          ("media", MEDIA)):  # fmt: skip
        if _under(domain, path, entries):
            return Cited(kind, domain, domain)  # type: ignore[arg-type]
    if domain.endswith(_OFFICIAL_ENDINGS):
        return Cited("other", domain, domain)
    words = f"{domain} {path}"
    if any(w in words for w in _DIRECTORY_WORDS):
        return Cited("directory", domain, domain)
    if any(w in domain for w in _MEDIA_WORDS):
        return Cited("media", domain, domain)
    return Cited("other", domain, domain)
