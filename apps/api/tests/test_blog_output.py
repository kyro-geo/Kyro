"""Article output: Markdown, HTML, text and Word, with the metadata block (FR-5.4, BR-19,
FT-19). No text of a draft becomes markup, a script or an attribute."""

import io
import re
import zipfile
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from kyro_api.blog.drafts import Draft
from kyro_api.blog.output import as_docx, as_html, as_markdown, as_text, to_html


def draft(**changes: Any) -> Draft:
    now = datetime.now(UTC)
    values: dict[str, Any] = {
        "id": uuid4(), "task_id": None, "job_id": None, "mode": "own", "language": "en",
        "topic": "Fees", "format": "guide", "city": "Lahore", "prompt_ids": [],
        "title": "Annual return fees", "version": 1, "passages": [],
        "body": "Returns cost Rs 15,000.\n\n## What it costs\n\n- **Salaried**: Rs 15,000\n"
                "- Business: [ADD VERIFIED STAT]\n\n> Plan ahead.\n\n```\ncode <b>\n```",
        "seo": {"meta_title": "Annual return fees", "meta_description": "What it costs.",
                "slug": "annual-return-fees", "canonical_url": "https://a.example/blog/fees"},
        "evidence_changed": False, "export_kind": None, "exported_at": None, "live_url": None,
        "detected_at": None, "confirmed_at": None, "created_at": now, "updated_at": now,
        "versions": [],
    }  # fmt: skip
    return Draft.model_validate(values | changes)


def test_markdown_carries_the_metadata_block() -> None:
    text = as_markdown(draft())
    assert text.startswith("---\nMeta title: Annual return fees\n")
    assert "URL slug: annual-return-fees" in text and "# Annual return fees" in text


def test_html_has_the_safe_subset() -> None:
    page = to_html(draft().body)
    assert "<h2>What it costs</h2>" in page
    assert "<ul><li><strong>Salaried</strong>: Rs 15,000</li>" in page
    assert "<blockquote><p>Plan ahead.</p></blockquote>" in page
    assert "<pre><code>code &lt;b&gt;</code></pre>" in page


@pytest.mark.parametrize(
    "line",
    [
        "<script>alert(1)</script>",
        "<img src=x onerror=alert(1)>",
        "[click](javascript:alert(1))",
        '![x](https://a.example/x.png" onerror="alert(1))',
        "[a](data:text/html,<script>alert(1)</script>)",
        "<!-- hidden -->",
    ],
)
def test_no_text_becomes_markup(line: str) -> None:
    page = to_html(line)
    tags = re.findall(r"<[^>]*>", page)
    assert all(tag in ("<p>", "</p>") for tag in tags), tags


def test_a_safe_link_and_image_render() -> None:
    page = to_html("See [our fees](https://a.example/fees) ![Office](https://a.example/o.png)")
    assert '<a href="https://a.example/fees">our fees</a>' in page
    assert '<img src="https://a.example/o.png" alt="Office">' in page


def test_the_html_page_head_is_escaped() -> None:
    page = as_html(
        draft(seo={"meta_title": '"><script>x</script>', "canonical_url": "javascript:x"})
    )
    assert "<script>x" not in page and "javascript:" not in page


def test_text_and_word() -> None:
    text = as_text(draft())
    assert text.startswith("Annual return fees\n") and "## " not in text
    with zipfile.ZipFile(io.BytesIO(as_docx(draft()))) as package:
        document = package.read("word/document.xml").decode()
    assert "Annual return fees" in document and "code <b>" not in document
