"""The network guard, against a real local HTTP server and forged name lookups."""

import contextlib
import gzip
import http.server
import socket
import ssl
import threading
import time
import tracemalloc
from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import dns.resolver
import httpcore2
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from kyro_api.crawler import network
from kyro_api.crawler.network import Fetcher, FetchError, is_public_address, public_url

PUBLIC = "93.184.215.14"

Handler = Callable[[http.server.BaseHTTPRequestHandler], None]


class Site:
    """A web server on this computer that the test reaches through a public-looking address."""

    def __init__(self) -> None:
        self.routes: dict[str, Handler] = {}
        self.requests: list[tuple[str, str]] = []
        self.connections: list[tuple[str, int]] = []
        self.names: dict[str, Sequence[str]] = {}
        site = self

        class RequestHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                site.requests.append((self.headers["Host"], self.path))
                site.routes[self.path](self)

            def log_message(self, *_: Any) -> None:
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RequestHandler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def resolve(self, host: str, timeout: float) -> Sequence[str]:
        return self.names.get(host, [PUBLIC])

    def connect(self, address: str, port: int, timeout: float) -> httpcore2.NetworkStream:
        self.connections.append((address, port))
        return network.connect("127.0.0.1", self.server.server_port, timeout)

    @property
    def fetcher(self) -> Fetcher:
        return Fetcher(self.resolve, self.connect)


@pytest.fixture
def site() -> Iterator[Site]:
    site = Site()
    yield site
    site.server.shutdown()
    site.server.server_close()


def reply(body: bytes = b"", status: int = 200, **headers: str) -> Handler:
    def handler(request: http.server.BaseHTTPRequestHandler) -> None:
        request.send_response(status)
        for name, value in headers.items():
            request.send_header(name.replace("_", "-"), value)
        request.end_headers()
        request.wfile.write(body)

    return handler


def code_of(call: Callable[[], object]) -> str:
    with pytest.raises(FetchError) as error:
        call()
    return error.value.code


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://example.com", "https://example.com/"),  # UT-10
        ("http://Shop.Example.COM./a b".replace(" ", "%20"), "http://shop.example.com/a%20b"),
        ("https://example.com:443/x?q=1#part", "https://example.com/x?q=1"),
        ("https://example.com/اردو", "https://example.com/%D8%A7%D8%B1%D8%AF%D9%88"),
        ("https://münchen.example/", "https://xn--mnchen-3ya.example/"),
    ],
)
def test_public_addresses_are_accepted_in_one_form(raw: str, expected: str) -> None:
    assert public_url(raw) == expected
    assert public_url(expected) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "example.com",
        "ftp://x",  # UT-10
        "file:///etc/passwd",
        "gopher://example.com/",
        "http://localhost",  # UT-10
        "http://localhost./",
        "http://a.localhost/",
        "http://db.internal/",
        "http://printer.local/",
        "http://intranet/",
        "http://127.0.0.1/",
        "http://10.0.0.1/",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://8.8.8.8/",  # Even a public one: a customer's site has a name.
        "http://2130706433/",
        "http://127.1/",
        "http://0x7f.0x0.0x0.0x1/",
        "http://site.0x7f000001/",
        "http://0177.0.0.1/",
        "http://[::1]/",
        "http://[v1.a]/",
        "http://example.com/\ud800",
        "http://example.com/?\ud800",
        "http://\ud800.com/",
        "http://[::ffff:127.0.0.1]/",
        "http://\uff11\uff12\uff17.0.0.1/",  # Full-width digits become ordinary ones.
        "http://127\u30020\u30020\u30021/",
        "https://user:password@example.com/",
        "https://example.com@10.0.0.1/",
        "https://example.com:8080/",
        "https://example.com:80/",
        "https://example.com:99999/",
        "https://example.com\\@10.0.0.1/",
        "https://exam ple.com/",
        "https://example.com/\r\nHost: internal",
        "https://-bad-.com/",
        "https://example..com/",
        "https://example.com/" + "a" * 2048,
    ],
)
def test_other_addresses_are_refused(raw: str) -> None:
    assert code_of(lambda: public_url(raw)) == "invalid_url"


@pytest.mark.parametrize("address", [PUBLIC, "1.1.1.1", "2606:4700:4700::1111"])
def test_public_ip_addresses(address: str) -> None:
    assert is_public_address(address)


@pytest.mark.parametrize(
    "address",
    [
        "0.0.0.0",  # noqa: S104 - an address to refuse
        "10.1.2.3",
        "100.64.0.1",
        "100.100.100.200",
        "127.0.0.1",
        "127.8.8.8",
        "168.63.129.16",
        "169.254.169.254",
        "172.16.0.1",
        "172.31.255.255",
        "192.0.0.192",
        "192.0.2.1",
        "192.168.0.1",
        "198.18.0.1",
        "224.0.0.1",
        "240.0.0.1",
        "255.255.255.255",
        "::",
        "::1",
        "::127.0.0.1",
        "::ffff:10.0.0.1",
        "::ffff:8.8.8.8",
        "64:ff9b::a00:1",
        "2001:0:4136:e378:8000:63bf:3fff:fdd2",
        "2001:db8::1",
        "2002:a00:1::",
        "fc00::1",
        "fd00:ec2::254",
        "2001:20::1",
        "2001:4:112::1",
        "2606:4700::5efe:10.0.0.1",
        "2606:4700::200:5efe:10.0.0.1",
        "fe80::1",
        "fe80::1%eth0",
        "fec0::1",
        "ff02::1",
        "not an address",
    ],
)
def test_private_and_special_ip_addresses(address: str) -> None:
    assert not is_public_address(address)


def test_reads_a_page_and_names_itself(site: Site) -> None:
    seen: list[str] = []

    def handler(request: http.server.BaseHTTPRequestHandler) -> None:
        seen.append(request.headers["User-Agent"])
        reply(b"hello", Content_Type="text/html")(request)

    site.routes["/a?b=1"] = handler
    page = site.fetcher.get("http://shop.example/a?b=1")
    assert (page.status, page.body, page.url) == (200, b"hello", "http://shop.example/a?b=1")
    assert page.headers["content-type"] == "text/html"
    assert "KyroBot" in seen[0]
    assert site.requests == [("shop.example", "/a?b=1")]
    assert site.connections == [(PUBLIC, 80)]


@pytest.mark.parametrize(
    "addresses", [["127.0.0.1"], ["169.254.169.254"], ["::1"], [PUBLIC, "10.0.0.5"]]
)
def test_a_name_that_points_inside_is_never_connected(site: Site, addresses: list[str]) -> None:
    site.names["evil.example"] = addresses
    assert code_of(lambda: site.fetcher.get("http://evil.example/")) == "blocked_address"
    assert site.connections == []


@pytest.mark.parametrize(
    ("location", "code"),
    [
        ("http://inside.example/secret", "blocked_address"),
        ("http://127.0.0.1/", "invalid_url"),
        ("//169.254.169.254/latest", "invalid_url"),
        ("http://localhost:6379/", "invalid_url"),
        ("file:///etc/passwd", "invalid_url"),
        ("http://[bad", "invalid_url"),
    ],
)
def test_a_redirect_cannot_lead_inside(site: Site, location: str, code: str) -> None:
    site.names["inside.example"] = ["192.168.1.10"]
    site.routes["/"] = reply(status=302, Location=location)
    assert code_of(lambda: site.fetcher.get("http://shop.example/")) == code
    assert len(site.connections) == 1


def test_the_checked_address_is_the_one_connected(site: Site) -> None:
    """DNS rebinding: the name is looked up once for each connection, not again to connect."""
    answers = [[PUBLIC], ["127.0.0.1"]]
    site.routes["/"] = reply(b"ok")
    fetcher = Fetcher(lambda host, timeout: answers.pop(0), site.connect)
    assert fetcher.get("http://shop.example/").body == b"ok"
    assert site.connections == [(PUBLIC, 80)]
    assert code_of(lambda: fetcher.get("http://shop.example/")) == "blocked_address"


def test_the_real_connector_gets_no_private_address() -> None:
    """Nothing is injected except the answer of the name server."""
    fetcher = Fetcher(resolver=lambda host, timeout: ["127.0.0.1"])
    assert code_of(lambda: fetcher.get("http://shop.example/")) == "blocked_address"


def test_redirects_are_followed_checked_and_limited(site: Site) -> None:
    site.routes["/old"] = reply(status=301, Location="/new")
    site.routes["/new"] = reply(b"moved")
    site.routes["/loop"] = reply(status=302, Location="/loop")
    page = site.fetcher.get("http://shop.example/old")
    assert (page.url, page.body) == ("http://shop.example/new", b"moved")

    site.requests.clear()
    assert (
        code_of(lambda: site.fetcher.get("http://shop.example/old", allow=lambda u: "new" not in u))
        == "not_allowed"
    )
    assert site.requests == [("shop.example", "/old")]
    assert code_of(lambda: site.fetcher.get("http://shop.example/loop")) == "too_many_redirects"


def test_the_size_limit_counts_unpacked_bytes(site: Site) -> None:
    bomb = gzip.compress(b"0" * 20_000_000)
    assert len(bomb) < 50_000
    site.routes["/bomb"] = reply(bomb, Content_Encoding="gzip")
    site.routes["/big"] = reply(b"0" * 1001)
    site.routes["/exact"] = reply(b"0" * 1000)
    site.routes["/zip"] = reply(gzip.compress(b"text"), Content_Encoding="gzip")
    site.routes["/brotli"] = reply(b"?", Content_Encoding="br")
    get = site.fetcher.get
    assert code_of(lambda: get("http://shop.example/bomb", max_bytes=1000)) == "too_large"
    assert code_of(lambda: get("http://shop.example/big", max_bytes=1000)) == "too_large"
    assert len(get("http://shop.example/exact", max_bytes=1000).body) == 1000
    assert get("http://shop.example/zip").body == b"text"
    assert code_of(lambda: get("http://shop.example/brotli")) == "unsupported_encoding"


@pytest.mark.parametrize("part", ["headers", "body"])
def test_a_slow_server_cannot_hold_the_crawler(site: Site, part: str) -> None:
    def drip(request: http.server.BaseHTTPRequestHandler) -> None:
        start = b"HTTP/1.1 200 OK\r\nX-Slow: " if part == "headers" else b"HTTP/1.1 200 OK\r\n\r\n"
        try:
            request.wfile.write(start)
            for _ in range(60):
                request.wfile.write(b"a")
                request.wfile.flush()
                time.sleep(0.05)
        except OSError:
            pass

    site.routes["/"] = drip
    started = time.monotonic()
    assert code_of(lambda: site.fetcher.get("http://shop.example/", timeout=0.5)) == "timeout"
    assert time.monotonic() - started < 1.5


def test_failures_have_a_code(site: Site) -> None:
    def no_such_name(host: str, timeout: float) -> Sequence[str]:
        raise dns.resolver.NXDOMAIN

    def refuse(address: str, port: int, timeout: float) -> httpcore2.NetworkStream:
        raise httpcore2.ConnectError

    url = "http://shop.example/"
    assert code_of(lambda: Fetcher(no_such_name, site.connect).get(url)) == "dns"
    assert code_of(lambda: Fetcher(site.resolve, refuse).get(url)) == "connect"
    # The test server speaks no TLS.
    assert code_of(lambda: site.fetcher.get("https://shop.example/")) == "tls"


def test_the_next_address_is_tried_when_one_does_not_answer(site: Site) -> None:
    site.names["shop.example"] = ["1.1.1.1", PUBLIC]
    site.routes["/"] = reply(b"ok")

    def connector(address: str, port: int, timeout: float) -> httpcore2.NetworkStream:
        if address == "1.1.1.1":
            raise httpcore2.ConnectTimeout
        return site.connect(address, port, timeout)

    assert Fetcher(site.resolve, connector).get("http://shop.example/").body == b"ok"


def test_only_the_first_addresses_are_tried_but_all_are_checked(site: Site) -> None:
    tried: list[tuple[str, float]] = []

    def connector(address: str, port: int, timeout: float) -> httpcore2.NetworkStream:
        tried.append((address, timeout))
        raise httpcore2.ConnectTimeout

    many = [f"93.184.215.{n}" for n in range(1, 30)]
    site.names["shop.example"] = many
    fetcher = Fetcher(site.resolve, connector)
    assert code_of(lambda: fetcher.get("http://shop.example/", timeout=8)) == "timeout"
    assert [address for address, _ in tried] == many[:4]
    assert tried[0][1] <= 2  # A share of the time, so the others get a chance.
    site.names["shop.example"] = [*many, "10.0.0.1"]
    assert code_of(lambda: fetcher.get("http://shop.example/")) == "blocked_address"


def test_other_ports_are_refused_at_the_connection_too() -> None:
    backend = network._GuardedBackend(
        lambda host, timeout: [PUBLIC], network.connect, network._Deadline(1), 1000
    )
    assert code_of(lambda: backend.connect_tcp("shop.example", 6379)) == "blocked_address"


def test_the_checked_address_is_the_one_requested(site: Site) -> None:
    """Paths that two URL parsers read differently."""
    seen: list[str] = []
    for path in ("/private;x=1?q=2", "/a;b/c;d", "/%2e%2e/x", "/a?b?c;d"):
        site.routes[path] = reply(b"ok")
        page = site.fetcher.get(f"http://shop.example{path}", allow=lambda u: not seen.append(u))
        assert page.url == seen[-1] == f"http://shop.example{path}"
        assert site.requests[-1] == ("shop.example", path)


def test_redirects_to_urdu_and_spaced_paths(site: Site) -> None:
    urdu = "/%D8%A7%D8%B1%D8%AF%D9%88"

    def redirect(request: http.server.BaseHTTPRequestHandler) -> None:
        request.wfile.write("HTTP/1.1 302 Found\r\nLocation: /اردو\r\n\r\n".encode())

    site.routes |= {"/": redirect, urdu: reply(b"urdu"), "/a%20b": reply(b"space")}
    site.routes["/space"] = reply(status=302, Location="/a b")
    assert site.fetcher.get("http://shop.example/").url == f"http://shop.example{urdu}"
    assert site.fetcher.get("http://shop.example/space").body == b"space"


def test_everything_the_server_sends_is_counted(site: Site, monkeypatch: Any) -> None:
    """Compressed data that unpacks to nothing would otherwise never reach the limit."""
    monkeypatch.setattr(network, "MAX_OVERHEAD_BYTES", 50_000)
    header = gzip.compress(b"")[:10]
    empty_blocks = header + b"\x00\x00\x00\xff\xff" * 100_000
    site.routes["/"] = reply(empty_blocks, Content_Encoding="gzip")
    assert code_of(lambda: site.fetcher.get("http://shop.example/", max_bytes=1000)) == "too_large"


def test_a_compressed_bomb_is_not_unpacked(site: Site) -> None:
    site.routes["/"] = reply(gzip.compress(b"0" * 100_000_000), Content_Encoding="gzip")
    tracemalloc.start()
    try:
        assert code_of(lambda: site.fetcher.get("http://shop.example/")) == "too_large"
        assert tracemalloc.get_traced_memory()[1] < 30_000_000
    finally:
        tracemalloc.stop()


def test_gzip_files_must_be_complete(site: Site) -> None:
    site.routes["/two"] = reply(
        gzip.compress(b"one") + gzip.compress(b"two"), Content_Encoding="gzip"
    )
    site.routes["/cut"] = reply(gzip.compress(b"text" * 99)[:-9], Content_Encoding="gzip")
    site.routes["/none"] = reply(b"", status=204, Content_Encoding="gzip")
    assert site.fetcher.get("http://shop.example/two").body == b"onetwo"
    assert site.fetcher.get("http://shop.example/none").body == b""
    assert code_of(lambda: site.fetcher.get("http://shop.example/cut")) == "protocol"


def test_repeated_headers_are_kept(site: Site) -> None:
    def handler(request: http.server.BaseHTTPRequestHandler) -> None:
        request.send_response(200)
        request.send_header("X-Robots-Tag", "noindex")
        request.send_header("X-Robots-Tag", "other")
        request.end_headers()

    site.routes["/"] = handler
    page = site.fetcher.get("http://shop.example/")
    assert page.headers["x-robots-tag"] == "noindex, other"


@pytest.mark.parametrize(
    "raw",
    [
        b"nonsense\r\n\r\n",
        b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\nContent-Length: 6\r\n\r\nhello",
        b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nZZ\r\n",
        b"HTTP/1.1 200 OK\r\nX: " + b"a" * 200_000,
        b"",
    ],
)
def test_malformed_answers_give_a_code(site: Site, raw: bytes) -> None:
    site.routes["/"] = lambda request: request.wfile.write(raw) and None
    assert code_of(lambda: site.fetcher.get("http://shop.example/")) in ("protocol", "connect")


def test_one_time_limit_covers_all_redirects(site: Site) -> None:
    def slow(request: http.server.BaseHTTPRequestHandler) -> None:
        time.sleep(0.2)
        reply(status=302, Location="/")(request)

    site.routes["/"] = slow
    assert code_of(lambda: site.fetcher.get("http://shop.example/", timeout=0.5)) == "timeout"


def test_a_redirect_is_followed_without_reading_its_body(site: Site) -> None:
    site.routes["/"] = reply(b"0" * 3_000_000, status=302, Location="/next")
    site.routes["/next"] = reply(b"ok")
    assert site.fetcher.get("http://shop.example/", max_bytes=10).body == b"ok"


@pytest.fixture
def certificate(tmp_path: Path) -> Path:
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "shop.example")])
    now = datetime.now(UTC)
    signed = (
        x509.CertificateBuilder(name, name, key.public_key(), x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("shop.example")]), False)
        .sign(key, hashes.SHA256())
    )
    file = tmp_path / "certificate.pem"
    file.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        + signed.public_bytes(serialization.Encoding.PEM)
    )
    return file


def test_certificates_are_checked(site: Site, certificate: Path, monkeypatch: Any) -> None:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate)
    site.server.socket = context.wrap_socket(site.server.socket, server_side=True)
    monkeypatch.setattr(site.server, "handle_error", lambda *_: None)
    site.routes["/"] = reply(b"ok")
    assert code_of(lambda: site.fetcher.get("https://shop.example/")) == "tls"

    # The same server is read once its certificate is trusted, and only under its own name.
    trusted = ssl.create_default_context(cafile=str(certificate))
    monkeypatch.setattr(httpcore2._sync.connection, "default_ssl_context", lambda: trusted)
    assert site.fetcher.get("https://shop.example/").body == b"ok"
    assert code_of(lambda: site.fetcher.get("https://other.example/")) == "tls"


@pytest.mark.parametrize("silent", [True, False])
def test_tls_has_the_same_time_limit(silent: bool) -> None:
    def serve(server: socket.socket) -> None:
        peer, _ = server.accept()
        with peer:
            for byte in b"\x16\x03\x03\x40\x00" + b"\x02" * 60:
                if not silent:
                    with contextlib.suppress(OSError):
                        peer.sendall(bytes([byte]))
                time.sleep(0.03)

    with socket.create_server(("127.0.0.1", 0)) as server:
        threading.Thread(target=serve, args=(server,), daemon=True).start()
        port = server.getsockname()[1]
        fetcher = Fetcher(
            lambda host, timeout: [PUBLIC],
            lambda address, _, timeout: network.connect("127.0.0.1", port, timeout),
        )
        started = time.monotonic()
        assert code_of(lambda: fetcher.get("https://shop.example/", timeout=0.5)) == "timeout"
        assert time.monotonic() - started < 1.5


def test_name_lookup_returns_every_address(monkeypatch: Any) -> None:
    calls: list[tuple[str, bool]] = []

    class Answers:
        def addresses(self) -> list[str]:
            return [PUBLIC, "10.0.0.1"]

    class Resolver:
        lifetime = 5.0

        def resolve_name(self, name: str, search: bool) -> Answers:
            calls.append((name, search))
            assert self.lifetime <= 3
            return Answers()

    monkeypatch.setattr(dns.resolver, "Resolver", Resolver)
    assert network.resolve("shop.example", 10) == [PUBLIC, "10.0.0.1"]
    assert calls == [("shop.example.", False)]  # The final dot: never a local suffix.
