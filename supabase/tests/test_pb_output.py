"""Page Builder preview and download on a real database (FR-6.6, FR-6.8, BR-19, FT-87, D-101).
The pages are written by the recorded writer of `test_pb_generation`; nothing is called."""

import io
import json
import re
import zipfile
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api.improve import jsonld
from kyro_api.settings import Settings
from pydantic import SecretStr
from test_brands_api import code
from test_pb_generation import (
    checked_batch,
    forget_calls,  # noqa: F401  Autouse: drops the recorded calls.
    generate,
    work,
    writer,
)
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
CSV = (
    "city,facts,serves_place,address,phone\n"
    "Lahore,Van based in Gulberg; Arrival within 45 minutes; Geyser repairs in winter,yes,"
    "12 Main Boulevard Gulberg,042-111-000\n"
    "Karachi,Office on Tariq Road; Tanker water filters cleaned; Sunday visits by booking,yes,,\n"
    "Multan,Bore pumps for farmhouses; Two plumbers for big jobs; Visits by appointment,yes,,\n"
)


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"anthropic_api_key": SecretStr("not-a-real-key")})


def written(api: TestClient, db: Connection, settings: Settings) -> tuple[str, dict[str, str],
                                                                          str]:  # fmt: skip
    path, headers, _user, batch = checked_batch(api, db, settings, CSV)
    job = generate(api, path, batch, headers).json()
    assert work(db, job["id"], writer(), settings) == "succeeded"
    return path, headers, batch


def download(api: TestClient, path: str, batch: str, headers: dict[str, str]) -> Any:
    return api.get(f"{path}/page-builder/batches/{batch}/export", headers=headers)


def test_preview_shows_metadata_counts_schema_and_placeholders(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    path, headers, batch = written(api, db, settings)
    found = api.get(f"{path}/page-builder/batches/{batch}/preview", headers=headers)
    assert found.status_code == 200, found.text
    preview = found.json()
    template = db.execute("select template_id from pb_batches where id = %s", (batch,)).fetchone()
    assert template is not None
    shown = api.get(f"{path}/page-builder/templates/{template[0]}", headers=headers).json()
    assert shown["latest_batch_id"] == batch
    assert preview["can_export"] and preview["blocked"] is None and preview["not_written"] == 0
    pages = {p["slug"]: p for p in preview["pages"]}
    assert set(pages) == {"plumber-in-lahore", "plumber-in-karachi", "plumber-in-multan"}
    lahore = pages["plumber-in-lahore"]
    assert lahore["meta_title_chars"] == len(lahore["meta_title"])
    assert lahore["description_chars"] == len(lahore["description"]) > 0
    # FT-87: LocalBusiness only where an address was given; FAQPage where the page has its FAQ.
    assert lahore["schema_types"] == ["FAQPage", "LocalBusiness"]
    assert pages["plumber-in-karachi"]["schema_types"] == ["FAQPage"]
    assert "[DESCRIBE HOW YOU WORK WITH CLIENTS]" in lahore["placeholders"]


def test_the_zip_holds_every_page_and_tells_the_owner_what_to_fix(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    path, headers, batch = written(api, db, settings)
    response = download(api, path, batch, headers)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    package = zipfile.ZipFile(io.BytesIO(response.content))
    names = set(package.namelist())
    for slug in ("plumber-in-lahore", "plumber-in-karachi", "plumber-in-multan"):
        assert {f"pages/{slug}.html", f"pages/{slug}.txt"} <= names
    assert {"urls.txt", "sitemap-snippet.xml", "hub.html", "README.txt"} <= names
    domain = db.execute(
        "select r.domain from pb_batches b join brands r on r.id = b.brand_id where b.id = %s",
        (batch,),
    ).fetchone()
    assert domain is not None
    urls = package.read("urls.txt").decode().split()
    assert f"https://{domain[0]}/plumber-in-lahore/" in urls and len(urls) == 3
    readme = package.read("README.txt").decode()
    assert "does not publish" in readme and "[DESCRIBE HOW YOU WORK WITH CLIENTS]" in readme
    html = package.read("pages/plumber-in-lahore.html").decode()
    assert "<h1>Plumber in Lahore</h1>" in html and "Van based in Gulberg" in html
    assert '<meta property="og:url" content="https://' in html
    blocks = re.findall(r'<script type="application/ld\+json">\n(.*?)\n</script>', html, re.S)
    assert [json.loads(b)["@type"] for b in blocks] == ["FAQPage", "LocalBusiness"]
    assert all(jsonld.check(b, ("FAQPage", "LocalBusiness")).valid for b in blocks)
    karachi = package.read("pages/plumber-in-karachi.html").decode()
    assert "LocalBusiness" not in karachi
    first = db.execute("select exported_at from pb_batches where id = %s", (batch,)).fetchone()
    assert first is not None and first[0] is not None
    assert download(api, path, batch, headers).status_code == 200
    again = db.execute("select exported_at from pb_batches where id = %s", (batch,)).fetchone()
    assert again == first  # The first download's date starts the watch; later ones keep it.


def test_without_a_faq_there_is_no_faq_schema(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    path, headers, batch = written(api, db, settings)
    db.execute(
        "update pb_templates set body = jsonb_set(body, '{faq}', 'false') "
        "where id = (select template_id from pb_batches where id = %s)",
        (batch,),
    )
    preview = api.get(f"{path}/page-builder/batches/{batch}/preview", headers=headers).json()
    pages = {p["slug"]: p for p in preview["pages"]}
    assert pages["plumber-in-lahore"]["schema_types"] == ["LocalBusiness"]
    assert pages["plumber-in-karachi"]["schema_types"] == []


def test_colliding_addresses_and_unwritten_batches_are_refused_whole(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    path, headers, _user, unwritten = checked_batch(api, db, settings, CSV)
    assert code(download(api, path, unwritten, headers)) == (409, "nothing_written")
    path, headers, batch = written(api, db, settings)
    db.execute(
        "update pb_pages set slug = 'plumber-in-lahore' where batch_id = %s "
        "and slug = 'plumber-in-karachi'",
        (batch,),
    )
    refused = download(api, path, batch, headers)
    assert code(refused) == (409, "slug_collision")
    assert db.execute("select exported_at from pb_batches where id = %s",
                      (batch,)).fetchone() == (None,)  # fmt: skip
    preview = api.get(f"{path}/page-builder/batches/{batch}/preview", headers=headers).json()
    assert not preview["can_export"] and "plumber-in-lahore" in preview["blocked"]


def test_values_cannot_put_markup_into_a_page(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    path, headers, batch = written(api, db, settings)
    db.execute(
        "update pb_rows set facts = array['<script>alert(1)</script>', 'Two', 'Three'] "
        "where batch_id = %s and position = 1",
        (batch,),
    )
    package = zipfile.ZipFile(io.BytesIO(download(api, path, batch, headers).content))
    html = package.read("pages/plumber-in-lahore.html").decode()
    assert "<script>alert" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_starter_cannot_preview_or_download(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    path, headers, batch = written(api, db, settings)
    on_starter(db, headers)
    assert code(download(api, path, batch, headers))[0] == 402
    assert api.get(f"{path}/page-builder/batches/{batch}/preview",
                   headers=headers).status_code == 402  # fmt: skip
