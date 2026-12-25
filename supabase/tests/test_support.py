"""Support tickets: ask, answer, status, limits, privacy and emails (FR-8.7, BR-33, FT-32)."""

from typing import Any

import psycopg
from fastapi.testclient import TestClient
from kyro_api import mail, support
from kyro_api.settings import Settings
from test_admin_api import account, admin, audit_rows, auth, brand_of
from test_brands_api import code

Connection = psycopg.Connection[Any]
PATH = "/api/support/tickets"
SECRET = "Why was I charged twice on card 1234?"  # noqa: S105 - a customer's private words


def queued(db: Connection, kind: str) -> list[dict[str, Any]]:
    rows = db.execute(
        "select user_id, kind, ref, created_at from email_log where kind = %s and status = 'queued'"
        " order by created_at", (kind,)
    ).fetchall()  # fmt: skip
    return [dict(zip(("user_id", "kind", "ref", "created_at"), r, strict=True)) for r in rows]


def test_a_question_reaches_the_team_and_its_answer_comes_back(
    api: TestClient, db: Connection
) -> None:
    db.execute("delete from admin_roles")
    operator = admin(db, "operator")
    customer = account(db)
    asked = api.post(PATH, json={"question": SECRET}, headers=auth(customer))
    assert asked.status_code == 201, asked.text
    ticket = asked.json()
    assert (ticket["status"], ticket["messages"]) == ("open", [])
    settings = Settings(site_url="https://kyro.test")  # type: ignore[call-arg]
    [row] = [r for r in queued(db, "support_team") if r["ref"].startswith(ticket["id"])]
    assert row["user_id"] == operator
    told = mail.compose(db, row, settings)
    assert told is not None and "/admin?tab=tickets" in told.text
    assert "1234" not in told.text + told.subject

    [seen] = [t for t in api.get("/api/admin/tickets", headers=auth(operator)).json()
              if t["id"] == ticket["id"]]  # fmt: skip
    assert (seen["question"], seen["by_assistant"]) == (SECRET, False)
    answer = f"/api/admin/tickets/{ticket['id']}/answer"
    for _ in range(2):  # A second click sends nothing more.
        done = api.post(answer, json={"body": "One was\r\na hold."}, headers=auth(operator))
        assert done.status_code == 204, done.text
    mine = api.get(PATH, headers=auth(customer)).json()[0]
    assert mine["status"] == "answered"
    assert [(m["author"], m["body"]) for m in mine["messages"]] == [("team", "One was\na hold.")]
    [row] = [r for r in queued(db, "support_answer") if r["user_id"] == customer]
    told = mail.compose(db, row, settings)
    assert told is not None and "/help" in told.text and "hold" not in told.text
    assert audit_rows(db, operator) == [("ticket.answer", "ticket", ticket["id"], {})]

    # The customer writes back: open again, and the answer's email is not sent any more.
    more = api.post(f"{PATH}/{ticket['id']}/messages", json={"body": "Thank you, but which?"},
                    headers=auth(customer))  # fmt: skip
    assert (more.status_code, more.json()["status"]) == (201, "open")
    assert mail.compose(db, row, settings) is None
    assert len([r for r in queued(db, "support_team") if r["ref"].startswith(ticket["id"])]) == 2

    close = f"/api/admin/tickets/{ticket['id']}/close"
    assert api.post(close, headers=auth(operator)).status_code == 204
    assert api.post(close, headers=auth(operator)).status_code == 409
    late = api.post(f"{PATH}/{ticket['id']}/messages", json={"body": "Hello?"},
                    headers=auth(customer))  # fmt: skip
    assert code(late) == (409, "ticket_closed")


def test_the_same_question_is_one_ticket_and_a_day_has_a_limit(
    api: TestClient, db: Connection
) -> None:
    headers = auth(account(db))
    first = api.post(PATH, json={"question": "Same question"}, headers=headers).json()["id"]
    assert api.post(PATH, json={"question": "Same question"}, headers=headers).json()["id"] == first
    for n in range(support.MOST_TICKETS_DAY - 1):
        made = api.post(PATH, json={"question": f"Question {n}"}, headers=headers)
        assert made.status_code == 201
    refused = api.post(PATH, json={"question": "One more"}, headers=headers)
    assert code(refused) == (429, "too_many_tickets")
    for n in range(support.MOST_MESSAGES_DAY):
        assert api.post(f"{PATH}/{first}/messages", json={"body": f"More {n}"},
                        headers=headers).status_code == 201  # fmt: skip
    refused = api.post(f"{PATH}/{first}/messages", json={"body": "More"}, headers=headers)
    assert code(refused) == (429, "too_many_messages")


def test_tickets_are_private(api: TestClient, db: Connection) -> None:
    owner, other = account(db), account(db)
    ticket = api.post(PATH, json={"question": "Mine only"}, headers=auth(owner)).json()["id"]
    assert api.get(PATH, headers=auth(other)).json() == []
    sent = api.post(f"{PATH}/{ticket}/messages", json={"body": "Hi there"}, headers=auth(other))
    assert sent.status_code == 404
    brand = str(brand_of(db, owner))
    body = {"question": "About a brand", "brand_id": brand}
    assert api.post(PATH, json=body, headers=auth(other)).status_code == 404
    assert api.post(PATH, json=body, headers=auth(owner)).status_code == 201
    assert api.get(PATH).status_code == 401
    # A customer and a viewer cannot answer or close.
    viewer = admin(db, "viewer")
    for who in (owner, viewer):
        for act in ("answer", "close"):
            tried = api.post(f"/api/admin/tickets/{ticket}/{act}", json={"body": "x"},
                             headers=auth(who))  # fmt: skip
            assert tried.status_code == 404
