"""Export files (FR-4.6, D-064): edits applied in place, text escaped, nothing that runs."""

import io
import zipfile

import pytest
from kyro_api.improve.export import Applied, apply, as_docx, as_html, as_text


def test_edits_replace_their_original_and_new_blocks_follow() -> None:
    done = apply("A. B. C.", [("B.", "Bee."), ("", "New block.")])
    assert done == Applied("A. B. C.", "A. Bee. C.\n\nNew block.")


def test_a_missing_original_is_refused() -> None:
    with pytest.raises(ValueError):
        apply("A. B.", [("Z.", "Zed.")])


def test_html_and_word_escape_everything() -> None:
    hostile = [Applied("x", '<script>alert(1)</script> & "</p>"\nline two')]
    page = as_html("<b>Title</b>", "https://example.com/?a=<x>", hostile)
    assert "<script>alert" not in page and "&lt;script&gt;" in page and "<b>" not in page
    assert "line two" in page and "<br>" in page
    word = as_docx("T & Co", "https://example.com", hostile)
    with zipfile.ZipFile(io.BytesIO(word)) as package:
        document = package.read("word/document.xml").decode()
        assert "&lt;script&gt;" in document and "T &amp; Co" in document
        assert sorted(package.namelist()) == [
            "[Content_Types].xml", "_rels/.rels", "word/document.xml"
        ]  # fmt: skip
    assert as_text("T", "u", [Applied("a", "b")]).splitlines() == ["T", "u", "", "b"]
