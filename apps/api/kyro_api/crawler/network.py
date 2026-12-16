"""The only way Kyro reads an address that a customer or a web page supplied.

Protects against server-side request forgery (CLAUDE.md Section 2, rule 9). The address check runs
where the connection is opened, on the exact IP address that is used. A name that changes between
the check and the connection, or a redirect, therefore cannot reach a private address.
"""

import ipaddress
import re
import time
import zlib
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

import dns.exception
import dns.resolver
import httpcore2
import idna

ErrorCode = Literal[
    "invalid_url",
    "blocked_address",
    "not_allowed",
    "dns",
    "connect",
    "tls",
    "timeout",
    "protocol",
    "too_large",
    "too_many_redirects",
    "unsupported_encoding",
]

USER_AGENT_TOKEN = "KyroBot"  # noqa: S105 - the name that robots.txt rules refer to
USER_AGENT = f"Mozilla/5.0 (compatible; {USER_AGENT_TOKEN}/1.0; +https://github.com/kyro-geo/Kyro)"

MAX_URL_LENGTH = 2048
MAX_REDIRECTS = 5
MAX_BODY_BYTES = 5_000_000
TOTAL_TIMEOUT_SECONDS = 10.0  # BR-3: for the whole page, redirects included.
DNS_TIMEOUT_SECONDS = 3.0
MAX_ADDRESSES_TRIED = 4
# Headers, chunk sizes and compression that a server may send around the content.
MAX_OVERHEAD_BYTES = 1_000_000

_DEFAULT_PORTS = {"http": 80, "https": 443}
_LABEL = re.compile(r"[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?")
# Browsers and system libraries read a name that ends like this as an IPv4 address.
_NUMERIC_LABEL = re.compile(r"\d+|0x[0-9a-f]*")
_PRIVATE_SUFFIXES = ("localhost", "local", "internal", "home.arpa")
_FORBIDDEN_CHARACTERS = re.compile(r"[\x00-\x20\x7f-\x9f\\]")

_PUBLIC_IPV6 = ipaddress.IPv6Network("2000::/3")
# Special uses. Some carry an IPv4 address inside, which could be a private one.
_SPECIAL_IPV6 = tuple(map(ipaddress.IPv6Network, ("2001::/23", "2002::/16")))
_BLOCKED_IPV4 = tuple(
    map(
        ipaddress.IPv4Network,
        (
            "168.63.129.16/32",  # Azure's internal service, on a public-looking address
            "192.0.0.0/24",  # protocol assignments; Oracle Cloud metadata
            "192.88.99.0/24",  # 6to4 relays
        ),
    )
)

Resolver = Callable[[str, float], Sequence[str]]
Connector = Callable[[str, int, float], httpcore2.NetworkStream]


class FetchError(Exception):
    """`code` is safe to store and show. The message never repeats what the server sent."""

    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Page:
    url: str  # After redirects.
    status: int
    headers: dict[str, str]  # Lower-case names.
    body: bytes


def public_url(raw: str) -> str:
    """Return the normal form of a public http(s) address, or raise FetchError("invalid_url")."""
    raw = raw.strip()
    if not raw or len(raw) > MAX_URL_LENGTH or _FORBIDDEN_CHARACTERS.search(raw):
        raise FetchError("invalid_url")
    try:
        parts = urlsplit(raw)
        port = parts.port
        path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=~-._")
        query = quote(parts.query, safe="/%:@!$&'()*+,;=~-._?")
    except ValueError:  # Also UnicodeEncodeError.
        raise FetchError("invalid_url") from None
    if (
        parts.scheme not in _DEFAULT_PORTS
        or any(character in parts.netloc for character in "@[]")
        or port not in (None, _DEFAULT_PORTS[parts.scheme])
    ):
        raise FetchError("invalid_url")
    url = urlunsplit((parts.scheme, _public_host(parts.hostname or ""), path, query, ""))
    if len(url) > MAX_URL_LENGTH:
        raise FetchError("invalid_url")
    return url


def _public_host(host: str) -> str:
    host = host.removesuffix(".")
    if not host.isascii():
        try:
            host = idna.encode(host, uts46=True).decode("ascii")
        except idna.IDNAError:
            raise FetchError("invalid_url") from None
    labels = host.lower().split(".")
    host = ".".join(labels)
    if (
        len(labels) < 2
        or len(host) > 253
        or not all(_LABEL.fullmatch(label) for label in labels)
        or _NUMERIC_LABEL.fullmatch(labels[-1])
        or any(host.endswith(f".{suffix}") for suffix in _PRIVATE_SUFFIXES)
    ):
        raise FetchError("invalid_url")
    return host


def is_public_address(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        return (
            ip in _PUBLIC_IPV6
            and ip.is_global
            and not any(ip in network for network in _SPECIAL_IPV6)
            and (int(ip) >> 32) & 0xFCFFFFFF != 0x00005EFE  # ISATAP, also a tunnel
        )
    return (
        ip.is_global
        and not ip.is_multicast
        and not ip.is_reserved
        and not any(ip in network for network in _BLOCKED_IPV4)
    )


def resolve(host: str, timeout: float) -> Sequence[str]:
    """All addresses of the name. Unlike the system's own lookup, this one stops in time, so the
    slow name server of one site cannot hold up the others."""
    resolver = dns.resolver.Resolver()
    resolver.lifetime = min(timeout, DNS_TIMEOUT_SECONDS)
    # Only public DNS counts: no names from the hosts file, no search domain of the server.
    answers = resolver.resolve_name(f"{host}.", search=False)
    return list(answers.addresses())


def connect(address: str, port: int, timeout: float) -> httpcore2.NetworkStream:
    return httpcore2.SyncBackend().connect_tcp(address, port, timeout=timeout)


class _Deadline:
    def __init__(self, seconds: float) -> None:
        self._end = time.monotonic() + seconds

    def remaining(self) -> float:
        left = self._end - time.monotonic()
        if left <= 0:
            raise FetchError("timeout")
        return left


class _DeadlineStream(httpcore2.NetworkStream):
    """Applies one deadline and one size limit to everything the server sends."""

    def __init__(
        self, stream: httpcore2.NetworkStream, deadline: _Deadline, max_bytes: int
    ) -> None:
        self._stream = stream
        self._deadline = deadline
        self._bytes_left = max_bytes

    def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        data = self._stream.read(max_bytes, self._deadline.remaining())
        self._bytes_left -= len(data)
        if self._bytes_left < 0:
            raise FetchError("too_large")
        return data

    def write(self, buffer: bytes, timeout: float | None = None) -> None:
        self._stream.write(buffer, self._deadline.remaining())

    def close(self) -> None:
        self._stream.close()

    def start_tls(
        self, ssl_context: Any, server_hostname: str | None = None, timeout: float | None = None
    ) -> httpcore2.NetworkStream:
        remaining = self._deadline.remaining()
        try:
            stream = self._stream.start_tls(ssl_context, server_hostname, remaining)
        except httpcore2.ConnectError:
            raise FetchError("tls") from None
        return _DeadlineStream(stream, self._deadline, self._bytes_left)

    def get_extra_info(self, info: str) -> Any:
        return self._stream.get_extra_info(info)


class _GuardedBackend(httpcore2.NetworkBackend):
    def __init__(
        self, resolver: Resolver, connector: Connector, deadline: _Deadline, max_bytes: int
    ) -> None:
        self._resolver = resolver
        self._connector = connector
        self._deadline = deadline
        self._max_bytes = max_bytes

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[Any] | None = None,
    ) -> httpcore2.NetworkStream:
        if port not in _DEFAULT_PORTS.values():
            raise FetchError("blocked_address")
        try:
            addresses = self._resolver(host, self._deadline.remaining())
        except (dns.exception.DNSException, OSError, ValueError):
            raise FetchError("dns") from None
        if not addresses:
            raise FetchError("dns")
        # One private address is enough to refuse: an honest public site has none.
        if not all(map(is_public_address, addresses)):
            raise FetchError("blocked_address")
        addresses = addresses[:MAX_ADDRESSES_TRIED]
        error: httpcore2.NetworkError | httpcore2.TimeoutException | None = None
        for position, address in enumerate(addresses):
            # Leaves time for the next address when this one does not answer.
            share = self._deadline.remaining() / (len(addresses) - position)
            try:
                stream = self._connector(address, port, share)
            except (httpcore2.NetworkError, httpcore2.TimeoutException) as failure:
                error = failure
            else:
                return _DeadlineStream(stream, self._deadline, self._max_bytes)
        raise error or FetchError("connect")

    def connect_unix_socket(self, *_: Any, **__: Any) -> httpcore2.NetworkStream:
        raise FetchError("blocked_address")


class Fetcher:
    """`resolver` and `connector` are replaced in tests only. The address check is not optional."""

    def __init__(self, resolver: Resolver = resolve, connector: Connector = connect) -> None:
        self._resolver = resolver
        self._connector = connector

    def get(
        self,
        url: str,
        *,
        allow: Callable[[str], bool] = lambda _: True,
        accept: str = "*/*",
        max_bytes: int = MAX_BODY_BYTES,
        timeout: float = TOTAL_TIMEOUT_SECONDS,
    ) -> Page:
        """Read one page. `allow` sees every address before it is requested, redirects included."""
        deadline = _Deadline(timeout)
        headers = [
            ("User-Agent", USER_AGENT),
            ("Accept", accept),
            ("Accept-Encoding", "gzip"),
            ("Connection", "close"),
        ]
        for _ in range(MAX_REDIRECTS + 1):
            url = public_url(url)
            if not allow(url):
                raise FetchError("not_allowed")
            page = self._request(url, headers, max_bytes, deadline)
            location = page.headers.get("location")
            if page.status not in (301, 302, 303, 307, 308) or not location:
                return page
            try:
                url = urljoin(url, location.strip().replace(" ", "%20"))
            except ValueError:
                raise FetchError("invalid_url") from None
        raise FetchError("too_many_redirects")

    def _request(
        self, url: str, headers: list[tuple[str, str]], max_bytes: int, deadline: _Deadline
    ) -> Page:
        backend = _GuardedBackend(
            self._resolver, self._connector, deadline, max_bytes + MAX_OVERHEAD_BYTES
        )
        # httpcore2 would parse the text again, and differently. Give it the parts instead, so it
        # requests exactly what was checked.
        parts = urlsplit(url)
        target = httpcore2.URL(
            scheme=parts.scheme,
            host=parts.netloc,
            target=parts.path + (f"?{parts.query}" if parts.query else ""),
        )
        try:
            with (
                httpcore2.ConnectionPool(network_backend=backend) as pool,
                pool.stream("GET", target, headers=headers) as response,
            ):
                received = _headers(response.headers)
                redirect = 300 <= response.status < 400
                body = b"" if redirect else _read_body(response, received, max_bytes)
                return Page(url, response.status, received, body)
        except httpcore2.TimeoutException:
            raise FetchError("timeout") from None
        except httpcore2.NetworkError:
            raise FetchError("connect") from None
        except (httpcore2.ProtocolError, httpcore2.UnsupportedProtocol):
            raise FetchError("protocol") from None


def _headers(raw: Iterable[tuple[bytes, bytes]]) -> dict[str, str]:
    headers: dict[str, str] = {}
    for name, value in raw:
        try:
            text = value.decode("utf-8")
        except UnicodeDecodeError:
            text = value.decode("latin-1")
        key = name.decode("latin-1").lower()
        headers[key] = f"{headers[key]}, {text}" if key in headers else text
    return headers


def _read_body(response: httpcore2.Response, headers: dict[str, str], max_bytes: int) -> bytes:
    """Stop at `max_bytes`, counted after decompression, so a small file cannot fill the memory."""
    encoding = headers.get("content-encoding", "").strip().lower()
    if encoding not in ("identity", "", "gzip", "x-gzip"):
        raise FetchError("unsupported_encoding")
    body = bytearray()
    if not encoding.endswith("gzip"):
        for chunk in response.iter_stream():
            body += chunk
            if len(body) > max_bytes:
                raise FetchError("too_large")
        return bytes(body)

    unzip = zlib.decompressobj(wbits=31)
    started = False
    for chunk in response.iter_stream():
        while chunk:
            if unzip.eof:  # A gzip file may have several parts.
                unzip = zlib.decompressobj(wbits=31)
            started = True
            try:
                body += unzip.decompress(chunk, max_bytes - len(body) + 1)
            except zlib.error:
                raise FetchError("protocol") from None
            if len(body) > max_bytes:
                raise FetchError("too_large")
            chunk = unzip.unused_data
    if started and not unzip.eof:
        raise FetchError("protocol")
    return bytes(body)
