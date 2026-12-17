"""Turns the HTML of one page into text, passages, questions and facts (FR-1.6, FR-1.7, FR-1.10).

Reads the HTML as the server sent it, as most AI crawlers do. Nothing in the page is executed.
"""

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from lxml import etree, html

from kyro_api.crawler.network import FetchError, public_url

THIN_WORDS = 300  # BR-2
PASSAGE_WORDS = 120  # About what the embedding model reads of one passage.
QUESTION_ENDS = ("?", "؟")

_SKIPPED = {
    "script", "style", "noscript", "template", "svg", "iframe", "object", "select", "button",
    "nav", "title", "canvas", "audio", "video",
}  # fmt: skip
_HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6, "summary": 6, "dt": 6}
_INLINE = {
    "a", "abbr", "b", "bdi", "bdo", "cite", "code", "data", "em", "font", "i", "ins", "kbd",
    "mark", "q", "s", "small", "span", "strong", "sub", "sup", "time", "u", "var", "wbr",
}  # fmt: skip
_SPACE = re.compile(r"\s+")
_META_CHARSET = re.compile(rb"""<meta[^>]{0,200}?charset\s*=\s*["']?\s*([\w-]{1,40})""", re.I)
_HEADER_CHARSET = re.compile(r"""charset\s*=\s*["']?([\w-]{1,40})""", re.I)
_TRACKING = re.compile(r"^(utm_.*|gclid|fbclid|msclkid|mc_[ce]id|_ga)$")
_NOT_PAGES = re.compile(
    r"\.(pdf|jpe?g|png|gif|webp|avif|svg|ico|css|js|json|xml|zip|rar|gz|mp[34]|avi|mov|docx?"
    r"|xlsx?|pptx?|woff2?|ttf|apk|exe)$",
    re.I,
)
# Following these could change something on the site, or leads to private pages.
_ACTIONS = re.compile(
    r"/(wp-admin|wp-login|wp-json|cart|checkout|my-account|account|log-?in|log-?out|sign-?in"
    r"|sign-?out|feed|xmlrpc)(/|\.php|$)|[?&](add-to-cart|remove_item|action|replytocom)=",
    re.I,
)


@dataclass(frozen=True)
class Passage:
    stable_id: str
    heading_path: tuple[str, ...]
    text: str

    @property
    def content_hash(self) -> str:
        return digest(*self.heading_path, self.text)


@dataclass
class Content:
    url: str
    title: str = ""
    description: str = ""
    site_name: str = ""
    language: str = ""
    headings: list[tuple[int, str]] = field(default_factory=list)
    passages: list[Passage] = field(default_factory=list)
    questions: list[tuple[str, str]] = field(default_factory=list)
    jsonld: list[dict[str, Any]] = field(default_factory=list)
    invalid_jsonld: int = 0
    text: str = ""
    footer: str = ""
    links: list[str] = field(default_factory=list)
    has_list_or_table: bool = False
    noindex: bool = False
    needs_javascript: bool = False
    published: str | None = None
    modified: str | None = None

    @property
    def word_count(self) -> int:
        return len(self.text.split())

    @property
    def thin(self) -> bool:
        return self.word_count < THIN_WORDS

    @property
    def content_hash(self) -> str:
        facts = json.dumps([self.jsonld, self.questions], sort_keys=True, ensure_ascii=False)
        return digest(self.title, self.description, self.text, self.footer, facts)


def digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def clean(text: object) -> str:
    # Postgres does not store the null character.
    return _SPACE.sub(" ", str(text or "").replace("\x00", "")).strip()


def decode(body: bytes, content_type: str) -> str:
    names = [match.group(1) for match in [_HEADER_CHARSET.search(content_type)] if match]
    names += [m.group(1).decode("ascii") for m in [_META_CHARSET.search(body[:4096])] if m]
    for name in [*names, "utf-8"]:
        try:
            return body.decode(name)
        except (LookupError, UnicodeError):
            continue
    return body.decode("windows-1252", errors="replace")


def normal_link(base: str, href: str) -> str | None:
    """An address worth reading, in one form for each page, or None."""
    try:
        url = public_url(urljoin(base, href.strip()))
    except (FetchError, ValueError):
        return None
    if _NOT_PAGES.search(urlsplit(url).path) or _ACTIONS.search(url):
        return None
    parts = urlsplit(url)
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not _TRACKING.match(key)
    ]
    return urlunsplit(parts._replace(query=urlencode(query)))


def extract(url: str, body: bytes, content_type: str = "", robots_header: str = "") -> Content:
    content = Content(url=url)
    source = decode(body, content_type).replace("\x00", "")
    parser = html.HTMLParser(encoding="utf-8", remove_comments=True, remove_pis=True)
    try:
        root = html.document_fromstring(source.encode("utf-8", errors="replace"), parser=parser)
    except (etree.ParserError, etree.XMLSyntaxError):
        return content  # Empty page: no words, so it is reported as too little text.

    _read_head(content, root)
    content.noindex |= "noindex" in robots_header.lower() or "none" in robots_header.lower()
    _read_jsonld(content, root)
    links = {normal_link(url, href): None for href in root.xpath("//a[@href]/@href")}
    content.links = [link for link in links if link]
    _read_body(content, root)
    content.needs_javascript = content.word_count < 50 and _draws_itself(root, source)
    return content


def _read_head(content: Content, root: html.HtmlElement) -> None:
    content.title = clean(root.findtext(".//title"))
    content.language = clean(root.get("lang")).lower()[:20]
    meta = {
        clean(tag.get("name") or tag.get("property")).lower(): clean(tag.get("content"))
        for tag in reversed(root.xpath("//meta[@content][@name or @property]"))
    }
    content.description = meta.get("description") or meta.get("og:description", "")
    content.site_name = meta.get("og:site_name", "")
    robots = f"{meta.get('robots', '')},{meta.get('googlebot', '')}".lower()
    content.noindex = "noindex" in robots or "none" in robots.replace(" ", "").split(",")
    content.published = meta.get("article:published_time") or None
    content.modified = meta.get("article:modified_time") or meta.get("og:updated_time") or None


def _read_jsonld(content: Content, root: html.HtmlElement) -> None:
    for tag in root.xpath("//script[contains(@type, 'ld+json')]"):
        try:
            data = _storable(json.loads(tag.text or "", strict=False))
        except (ValueError, RecursionError):
            content.invalid_jsonld += 1
            continue
        for item in data if isinstance(data, list) else [data]:
            graph = item.get("@graph") if isinstance(item, dict) else None
            for node in graph if isinstance(graph, list) else [item]:
                if isinstance(node, dict):
                    content.jsonld.append(node)
                else:
                    content.invalid_jsonld += 1
    for node in content.jsonld:
        content.published = content.published or _text_or_none(node.get("datePublished"))
        content.modified = content.modified or _text_or_none(node.get("dateModified"))
        if "FAQPage" in types(node):
            entities = node.get("mainEntity")
            for entity in entities if isinstance(entities, list) else [entities]:
                if isinstance(entity, dict) and (question := clean(entity.get("name"))):
                    answer = entity.get("acceptedAnswer")
                    text = answer.get("text") if isinstance(answer, dict) else ""
                    content.questions.append((question, clean(text)))


def _storable(value: Any) -> Any:
    """Without the values that JSON text can hold and Postgres refuses."""
    if isinstance(value, str):
        return value.replace("\x00", "").encode("utf-8", errors="ignore").decode()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, list):
        return [_storable(item) for item in value]
    if isinstance(value, dict):
        return {_storable(key): _storable(item) for key, item in value.items()}
    return value


def types(node: dict[str, Any]) -> set[str]:
    value = node.get("@type")
    return {str(item) for item in (value if isinstance(value, list) else [value]) if item}


def _text_or_none(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


class _Sections:
    """Collects text under the path of headings it stands below."""

    def __init__(self) -> None:
        self.path: list[tuple[int, str]] = []
        self.sections: list[tuple[tuple[str, ...], list[str]]] = [((), [])]
        self.line: list[str] = []
        self.footer: list[str] = []

    def end_line(self, in_footer: bool) -> None:
        text = clean("".join(self.line))
        self.line.clear()
        if text:
            (self.footer if in_footer else self.sections[-1][1]).append(text)

    def heading(self, level: int, text: str) -> None:
        while self.path and self.path[-1][0] >= level:
            self.path.pop()
        self.path.append((level, text))
        self.sections.append((tuple(title for _, title in self.path), []))


def _read_body(content: Content, root: html.HtmlElement) -> None:
    # All of it: without a <body> tag, which is optional, the parser leaves the text in the head.
    found = _Sections()
    footer_depth = 0
    heading_depth = 0  # A heading may hold blocks; they belong to its title.
    walker = etree.iterwalk(root, events=("start", "end"))
    for event, element in walker:
        tag = element.tag
        if event == "start":
            if tag in _SKIPPED or element.get("hidden") is not None:
                walker.skip_subtree()
                continue
            if tag not in _INLINE and heading_depth == 0:
                found.end_line(footer_depth > 0)
            elif tag not in _INLINE:
                found.line.append(" ")
            footer_depth += tag == "footer"
            heading_depth += tag in _HEADINGS
            if footer_depth == 0 and tag in ("ul", "ol", "table"):
                content.has_list_or_table = True
            if tag == "br":
                found.line.append(" ")
            found.line.append(element.text or "")
            continue
        hidden = tag in _SKIPPED or element.get("hidden") is not None
        heading_depth -= tag in _HEADINGS and not hidden
        if heading_depth > 0:
            pass
        elif not hidden and tag in _HEADINGS and footer_depth == 0:
            text = clean("".join(found.line))
            found.line.clear()
            if text:
                content.headings.append((_HEADINGS[tag], text))
                found.heading(_HEADINGS[tag], text)
        elif tag not in _INLINE:
            found.end_line(footer_depth > 0)
        footer_depth -= tag == "footer" and not hidden
        if element is not root:
            found.line.append(element.tail or "")
    found.end_line(False)

    content.footer = "\n".join(found.footer)
    content.text = "\n".join(
        line for path, lines in found.sections for line in [*path[-1:], *lines]
    )
    content.passages = _passages(content.url, found.sections)
    for path, lines in found.sections:
        if path and path[-1].endswith(QUESTION_ENDS) and lines:
            content.questions.append((path[-1], " ".join(lines)))


def _passages(url: str, sections: list[tuple[tuple[str, ...], list[str]]]) -> list[Passage]:
    passages: list[Passage] = []
    seen: dict[tuple[str, ...], int] = {}
    for path, lines in sections:
        words = " ".join(lines).split()
        cuts = [*range(0, len(words), PASSAGE_WORDS), len(words)]
        # A last part of a few words would say nothing alone.
        if len(cuts) > 2 and cuts[-1] - cuts[-2] < PASSAGE_WORDS // 4:
            del cuts[-2]
        for start, end in pairwise(cuts):
            number = seen[path] = seen.get(path, 0) + 1
            stable_id = digest(url, *path, str(number))[:32]
            passages.append(Passage(stable_id, path, " ".join(words[start:end])))
    return passages


def _draws_itself(root: html.HtmlElement, source: str) -> bool:
    """The page is an empty frame that a script fills in the browser."""
    frames = root.xpath("//*[@id='root' or @id='app' or @id='__next' or @id='__nuxt']")
    if any(not clean(frame.text_content()) for frame in frames):
        return True
    return bool(root.xpath("//script[@src]")) and "javascript" in " ".join(
        clean(tag.text_content()).lower() for tag in root.xpath("//noscript")
    )
