"""The free quality check of a batch on a real database (FR-6.7, FR-6.8, Algorithm 13, FT-70,
D-102). The embedder is a bag of words, so nothing is downloaded."""

from typing import Any
from uuid import UUID

import psycopg
from fastapi.testclient import TestClient
from kyro_api import jobs
from kyro_api.page_builder.checks import run
from kyro_api.settings import Settings
from seed import insert
from test_credits import left
from test_pb_batches import ready, template
from test_pb_quality import words_embedder  # type: ignore[import-not-found]

Connection = psycopg.Connection[Any]
GOOD = "Van based in Gulberg; Arrival in 45 minutes; Geyser repairs in winter"
CSV = (
    "city,facts,serves_place\n"
    f"Lahore,{GOOD},yes\n"
    "Karachi,Office on Tariq Road; Tanker water filters; Sunday visits by booking,yes\n"
    "Multan,Bore pumps for farmhouses,yes\n"
    "Quetta,Van based in Gulberg; Arrival in 45 minutes; Geyser repairs in the winter,yes\n"
)


def checked(api: TestClient, db: Connection, queue: Any, settings: Settings, csv: str = CSV
            ) -> tuple[str, dict[str, str], Any, str]:  # fmt: skip
    path, headers, user = ready(api, db)
    found = template(api, path, headers)
    made = api.post(f"{path}/page-builder/templates/{found['id']}/batches", json={"csv": csv},
                    headers=headers)  # fmt: skip
    assert made.status_code == 201, made.text
    batch = made.json()
    assert batch["status"] == "checking" and batch["pages"] == []
    assert (jobs.CHECK_PAGE_BATCH, batch["id"]) in queue.sent
    assert run(db, UUID(batch["id"]), embed=words_embedder, settings=settings) == "checked"
    return path, headers, user, batch["id"]


def test_pages_get_their_checks_and_addresses_free(
    api: TestClient, db: Connection, queue: Any, settings: Settings
) -> None:
    """FT-70: the copied page and the page with one fact are flagged; the warning shows; no
    credit is used."""
    path, headers, user, batch = checked(api, db, queue, settings)
    before = left(db, user)
    found = api.get(f"{path}/page-builder/batches/{batch}", headers=headers).json()
    assert found["status"] == "checked" and found["warning"]
    pages = {p["slug"]: p for p in found["pages"]}
    assert sorted(pages) == ["plumber-in-karachi", "plumber-in-lahore", "plumber-in-multan",
                             "plumber-in-quetta"]  # fmt: skip
    assert pages["plumber-in-lahore"]["title"] == "Plumber in Lahore"
    assert "similar" in pages["plumber-in-quetta"]["checks"]["flags"]
    assert pages["plumber-in-multan"]["checks"]["flags"] == ["few_facts"]
    assert pages["plumber-in-karachi"]["flagged"] is False
    assert found["thresholds"] == {"similarity_max": 0.85, "unique_share_min": 0.18,
                                   "facts_min": 3, "similarity_on": "variable"}  # fmt: skip
    assert left(db, user) == before
    # Run twice: the batch is no longer waiting, so nothing changes.
    assert run(db, UUID(batch), embed=words_embedder, settings=settings) == "checked"
    count = db.execute("select count(*) from pb_pages where batch_id = %s", (batch,)).fetchone()
    assert count == (4,)


def test_an_address_the_site_already_has_is_flagged(
    api: TestClient, db: Connection, queue: Any, settings: Settings
) -> None:
    """FR-6.8: a slug collision is flagged before export."""
    path, headers, _, _ = checked(api, db, queue, settings)
    brand = path.rsplit("/", 1)[1]
    insert(db, "pages", brand_id=brand, url="https://shop.example/services/plumber-in-karachi/")
    found = template(api, path, headers)
    batch = api.post(f"{path}/page-builder/templates/{found['id']}/batches", json={"csv": CSV},
                     headers=headers).json()  # fmt: skip
    run(db, UUID(batch["id"]), embed=words_embedder, settings=settings)
    pages = api.get(f"{path}/page-builder/batches/{batch['id']}", headers=headers).json()["pages"]
    problems = {p["slug"]: p["checks"]["slug_problem"] for p in pages}
    assert problems["plumber-in-karachi"] == "exists" and problems["plumber-in-lahore"] is None


def test_a_batch_with_no_valid_row_is_not_queued(
    api: TestClient, db: Connection, queue: Any
) -> None:
    path, headers, _ = ready(api, db)
    found = template(api, path, headers)
    batch = api.post(f"{path}/page-builder/templates/{found['id']}/batches",
                     json={"csv": "city,facts,serves_place\nLahore,,yes\n"},
                     headers=headers).json()  # fmt: skip
    assert batch["status"] == "draft" and batch["estimate"]["pages"] == 0
    assert not [s for s in queue.sent if s[0] == jobs.CHECK_PAGE_BATCH]
