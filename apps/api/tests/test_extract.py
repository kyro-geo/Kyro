from kyro_api.crawler.extract import decode, extract, normal_link

PAGE = """<!doctype html><html lang="en-PK"><head>
<title> Example Dental  Clinic </title>
<meta name="description" content="Dentists in Multan">
<meta property="og:site_name" content="Example Dental">
<script type="application/ld+json">{"@graph": [
  {"@type": ["Dentist", "LocalBusiness"], "name": "Example Dental", "dateModified": "2026-05-01"},
  {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": "Do you open on Sunday?",
    "acceptedAnswer": {"@type": "Answer", "text": "Yes."}}]}]}</script>
<script type="application/ld+json">{broken</script>
<script>var secret = "not text"</script>
</head><body>
<nav><a href="/about">Menu</a></nav>
<h1><div>Dentists</div> in <em>Multan</em></h1>
<p>We treat <b>teeth</b>.<script>alert(1)</script></p><div hidden>hidden words</div>
<h2>Prices</h2><ul><li>Check-up</li><li>Cleaning</li></ul>
<h2>How long does a visit take?</h2><p>About 30 minutes.</p>
<h2>Prices</h2><p>Again.</p>
<a href="/contact?utm_source=x&b=1#map">Contact</a><a href="/brochure.pdf">PDF</a>
<a href="mailto:a@example.com">Mail</a><a href="/wp-login.php">Log in</a>
<a href="/shop?add-to-cart=3">Buy</a><a href="http://10.0.0.1/">Router</a>
<footer><h3>Visit us</h3><p>1 Example Road, Multan</p></footer>
</body></html>"""


def test_reads_the_facts_of_a_page() -> None:
    page = extract("https://clinic.example/", PAGE.encode(), "text/html; charset=utf-8")
    assert (page.title, page.language) == ("Example Dental Clinic", "en-pk")
    assert (page.description, page.site_name) == ("Dentists in Multan", "Example Dental")
    assert page.headings[0] == (1, "Dentists in Multan")
    assert [heading for level, heading in page.headings if level == 2] == [
        "Prices",
        "How long does a visit take?",
        "Prices",
    ]
    assert page.footer == "Visit us\n1 Example Road, Multan"
    assert "We treat teeth." in page.text
    for hidden in ("secret", "alert", "hidden words", "Menu", "Example Road"):
        assert hidden not in page.text
    assert page.has_list_or_table
    assert page.modified == "2026-05-01"
    assert (len(page.jsonld), page.invalid_jsonld) == (2, 1)  # Recorded, not dropped (FR-1.6).
    assert page.questions == [
        ("Do you open on Sunday?", "Yes."),
        ("How long does a visit take?", "About 30 minutes."),
    ]
    assert page.links == ["https://clinic.example/about", "https://clinic.example/contact?b=1"]


def test_passages_follow_the_headings_and_keep_their_id() -> None:
    """UT-19."""
    first = extract("https://clinic.example/", PAGE.encode())
    again = extract("https://clinic.example/", PAGE.encode())
    assert first.passages == again.passages
    assert first.content_hash == again.content_hash
    assert [p.heading_path[-1] for p in first.passages] == [
        "Dentists in Multan",
        "Prices",
        "How long does a visit take?",
        "Prices",
    ]
    assert len({p.stable_id for p in first.passages}) == 4

    changed = extract("https://clinic.example/", PAGE.replace("Cleaning", "Whitening").encode())
    assert [p.stable_id for p in changed.passages] == [p.stable_id for p in first.passages]
    assert [p.content_hash for p in changed.passages] != [p.content_hash for p in first.passages]


def test_long_sections_are_cut() -> None:
    page = extract("https://a.example/", f"<h1>T</h1><p>{'word ' * 250}</p>".encode())
    assert [len(p.text.split()) for p in page.passages] == [120, 130]


def test_thin_content() -> None:
    """UT-12."""
    for words, thin in ((299, True), (300, False), (0, True)):
        assert extract("https://a.example/", f"<p>{'word ' * words}</p>".encode()).thin is thin


def test_pages_that_need_javascript() -> None:
    empty = b'<body><div id="root"></div><script src="/app.js"></script></body>'
    assert extract("https://a.example/", empty).needs_javascript
    rendered = f'<body><div id="root"><p>{"word " * 60}</p></div></body>'.encode()
    assert not extract("https://a.example/", rendered).needs_javascript
    assert not extract("https://a.example/", b"<p>Short page</p>").needs_javascript


def test_noindex_in_the_page_or_the_header() -> None:
    assert extract("https://a.example/", b'<meta name="robots" content="NoIndex, follow">').noindex
    assert extract("https://a.example/", b"<p>x</p>", robots_header="noindex").noindex
    assert not extract("https://a.example/", b'<meta name="robots" content="index">').noindex


def test_text_encodings() -> None:
    urdu = "لاہور میں بہترین اکاؤنٹنٹ"
    assert decode(urdu.encode(), "text/html") == urdu
    assert decode(urdu.encode("windows-1256", "ignore"), "text/html; charset=windows-1256")
    assert decode("<meta charset='iso-8859-1'>é".encode("latin-1"), "").endswith("é")
    assert decode(b"caf\xe9", "text/html; charset=nonsense") == "café"
    page = extract("https://a.example/", f"<h1>{urdu}</h1><p>{urdu}؟</p>".encode())
    assert page.headings == [(1, urdu)]


def test_damaged_pages_do_not_stop_a_crawl() -> None:
    for body in (b"", b"\x00\x00", b"<", b"<p>a\x00b", b"<div>" * 5000, b"\xff\xfe<p>x"):
        assert "\x00" not in extract("https://a.example/", body).text


def test_links_keep_one_form() -> None:
    base = "https://a.example/dir/"
    assert normal_link(base, "../x?gclid=1") == "https://a.example/x"
    assert normal_link(base, "javascript:alert(1)") is None
    assert normal_link(base, "//[") is None
