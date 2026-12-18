"""JSON-LD on the API (FR-4.5, FT-38, D-063): built from stored data, free of credits, gated."""

import json
from typing import Any

import psycopg
from fastapi.testclient import TestClient
from seed import insert
from test_evidence import setup
from test_improve_diagnosis import site

Connection = psycopg.Connection[Any]


def test_a_block_from_the_page_and_evidence(api: TestClient, db: Connection) -> None:
    path, headers, brand = setup(api, db)
    _, pages = site(db, brand)
    db.execute(
        "update pages set text = 'Salaried returns cost Rs 5,000. Call 0300 1234567.' "
        "where id = %s",
        (pages[0],),
    )
    api.post(f"{path}/evidence", json={"text": "We file returns within 3 days."}, headers=headers)
    answer = api.post(
        f"{path}/pages/{pages[0]}/jsonld",
        json={
            "type": "FAQPage",
            "faqs": [
                {"question": "How fast?", "answer": "We file returns within 3 days."},
                {"question": "How many clients?", "answer": "We have 900 clients."},
            ],
        },
        headers=headers,
    )
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["valid"] and not body["complete"] and body["credits"] == 0
    texts = [q["acceptedAnswer"]["text"] for q in json.loads(body["json_ld"])["mainEntity"]]
    assert texts[0] == "We file returns within 3 days." and "900" not in texts[1]
    assert body["script"].startswith('<script type="application/ld+json">')
    org = api.post(f"{path}/pages/{pages[0]}/jsonld", json={"type": "Organization"},
                   headers=headers).json()  # fmt: skip
    assert json.loads(org["json_ld"])["telephone"] == "0300 1234567"


def test_gates_and_ownership(api: TestClient, db: Connection) -> None:
    path, headers, brand = setup(api, db, starter=False)
    _, pages = site(db, brand)
    free = api.post(f"{path}/pages/{pages[0]}/jsonld", json={"type": "Article"}, headers=headers)
    assert free.status_code == 402
    path, headers, brand = setup(api, db)
    _, mine = site(db, brand)
    rival = db.execute("insert into competitors (brand_id, domain, name) values (%s, "
                       "'rival.example', 'Rival') returning id", (brand,)).fetchone()  # fmt: skip
    assert rival is not None
    theirs = insert(db, "pages", brand_id=brand, competitor_id=rival[0],
                    url="https://rival.example/a")  # fmt: skip
    assert api.post(f"{path}/pages/{theirs}/jsonld", json={"type": "Article"},
                    headers=headers).status_code == 404  # fmt: skip
    other_path, other_headers, _ = setup(api, db)
    assert api.post(f"{other_path}/pages/{mine[0]}/jsonld", json={"type": "Article"},
                    headers=other_headers).status_code == 404  # fmt: skip
    wrong = api.post(f"{path}/pages/{mine[0]}/jsonld", json={"type": "Event"}, headers=headers)
    assert wrong.status_code == 422
