"""Accuracy Check (FR-2.13, Algorithm 7) against a real database, with a fake model."""

# ruff: noqa: F811 - the fixtures of test_measure are imported by name.

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg
from kyro_api.measure.accuracy import Claim, Claims, Judgment, check
from kyro_api.measure.openai import ProviderError, Usage
from kyro_api.measure.spend import Payer
from seed import create_user, insert
from test_measure import (  # noqa: F401
    FakeEngine,
    FakeReader,
    committed,
    guard,
    payer,
    questions,
    reply,
    run_all,
    said,
)

Connection = psycopg.Connection[Any]
ANSWER = "Shop is in Gulberg, Lahore. Shop charges Rs 5,000 for a check-up. Shop opens at 9."
SITE = ["Our clinic is in Model Town, Lahore.", "A check-up costs Rs 5,000.", "We sell shoes."]


def vector(n: int) -> list[float]:
    return [1.0 if i == n else 0.0 for i in range(384)]


class FakeChecker:
    provider = "openai"
    model = "judge-1"
    highest_cost = Decimal("0.01")

    def __init__(self, claims: list[Claim], judgments: list[Judgment]) -> None:
        self.claims, self.judgments = claims, judgments
        self.judged: list[tuple[str, list[str]]] = []

    def extract(self, question: str, answer: str, name: str, aliases: str) -> tuple[Claims, Usage]:
        assert name == "Shop"
        return Claims(claims=self.claims), Usage("judge-1", cost_usd=Decimal("0.001"))

    def judge(self, claim: str, passages: Sequence[str]) -> tuple[Judgment, Usage]:
        self.judged.append((claim, list(passages)))
        return self.judgments.pop(0), Usage("judge-1", cost_usd=Decimal("0.001"))


def embed(texts: Sequence[str]) -> list[list[float]]:
    return [vector(0) for _ in texts]


def site(connection: Connection, payer: Payer, texts: list[str]) -> None:
    page = insert(connection, "pages", brand_id=payer.brand_id, url="https://shop.example/")
    for n, text in enumerate(texts):
        insert(
            connection, "passages", brand_id=payer.brand_id, page_id=page, stable_id=f"s{n}",
            text=text, content_hash=f"h{n}", embedding=str(vector(n)),
        )  # fmt: skip


def answered(connection: Connection, payer: Payer, *, named: bool = True) -> UUID:
    questions(connection, payer, 1)
    reading = said("Shop", tone="neutral", quote="Shop") if named else said("Other")
    text = ANSWER if named else "Other opens at 9 in Gulberg."
    (run,) = run_all(connection, payer, FakeEngine(reply(text)), FakeReader(reading))
    return run


def claims(connection: Connection) -> list[tuple[Any, ...]]:
    return connection.execute(
        "select claim_text, verdict, evidence_quote, evidence_passage_id is not null, "
        "judge_model_id from claims order by claim_text"
    ).fetchall()


def test_claims_are_judged_against_the_site_and_quotes_are_checked(
    committed: Connection, payer: Payer
) -> None:
    site(committed, payer, SITE)
    run = answered(committed, payer)
    checker = FakeChecker(
        [
            Claim(type="location", claim="Shop is in Gulberg.", quote="Shop is in Gulberg"),
            Claim(
                type="price", claim="A check-up costs Rs 5,000.", quote="Rs 5,000 for a check-up"
            ),
            Claim(type="hours", claim="Shop opens at 8.", quote="opens at 8"),  # Not in the answer.
            Claim(type="hours", claim="Shop opens at 9.", quote="Shop opens at 9"),
        ],
        [  # In the order of the claims' wording.
            Judgment(verdict="supported", passage=2, quote="costs Rs 5,000"),
            Judgment(verdict="contradicted", passage=1, quote="clinic is in Model Town"),
            # The model names a quotation that is not in the passage: not a verdict on the facts.
            Judgment(verdict="supported", passage=3, quote="We open at 9"),
        ],
    )
    assert check(committed, run, checker, embed, guard(committed)) == 3  # type: ignore[arg-type]
    assert claims(committed) == [
        ("A check-up costs Rs 5,000.", "supported", "costs Rs 5,000", True, "judge-1"),
        ("Shop is in Gulberg.", "contradicted", "clinic is in Model Town", True, "judge-1"),
        ("Shop opens at 9.", "unverifiable", None, False, "judge-1"),
    ]
    # The closest passages are compared, the nearest first.
    assert checker.judged[0][1][0] == SITE[0]
    purposes = committed.execute(
        "select purpose, count(*) from llm_calls group by purpose order by purpose"
    ).fetchall()
    assert purposes == [
        ("accuracy_extract", 1),
        ("accuracy_judge", 3),
        ("parse", 1),
        ("probe", 1),
    ]

    # Again: nothing is asked or changed.
    assert check(committed, run, FakeChecker([], []), embed, guard(committed)) == 0  # type: ignore[arg-type]
    assert len(claims(committed)) == 3


def test_without_the_site_a_claim_is_unverifiable_and_no_judge_is_asked(
    committed: Connection, payer: Payer
) -> None:
    run = answered(committed, payer)
    checker = FakeChecker([Claim(type="hours", claim="Shop opens at 9.", quote="opens at 9")], [])
    assert check(committed, run, checker, embed, guard(committed)) == 1  # type: ignore[arg-type]
    assert claims(committed) == [("Shop opens at 9.", "unverifiable", None, False, None)]
    assert checker.judged == []


def test_answers_that_do_not_name_the_business_are_not_checked(
    committed: Connection, payer: Payer
) -> None:
    run = answered(committed, payer, named=False)
    checker = FakeChecker([Claim(type="hours", claim="x", quote="opens")], [])
    assert check(committed, run, checker, embed, guard(committed)) == 0  # type: ignore[arg-type]
    assert claims(committed) == []


def test_judgments_stop_at_the_weekly_allowance(committed: Connection, payer: Payer) -> None:
    insert(
        committed, "entitlement_overrides", user_id=payer.user_id,
        key="accuracy_judgments_per_brand_week", value="1", reason="test",
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )  # fmt: skip
    site(committed, payer, SITE)
    run = answered(committed, payer)
    checker = FakeChecker(
        [
            Claim(type="hours", claim="Shop opens at 9.", quote="Shop opens at 9"),
            Claim(type="location", claim="Shop is in Gulberg.", quote="Shop is in Gulberg"),
        ],
        [Judgment(verdict="unverifiable", passage=0, quote="")],
    )
    assert check(committed, run, checker, embed, guard(committed)) == 1  # type: ignore[arg-type]
    # Judged in the order of their wording: "opens at 9" waits for next week.
    assert [row[1] for row in claims(committed)] == ["unverifiable", None]


def test_the_owner_reads_the_claims_with_their_evidence(
    committed: Connection, payer: Payer, api: Any
) -> None:
    from test_brands_api import token

    site(committed, payer, SITE)
    run = answered(committed, payer)
    committed.execute("update auth.users set confirmed_at = now() where id = %s", (payer.user_id,))
    checker = FakeChecker(
        [Claim(type="location", claim="Shop is in Gulberg.", quote="Shop is in Gulberg")],
        [Judgment(verdict="contradicted", passage=1, quote="clinic is in Model Town")],
    )
    check(committed, run, checker, embed, guard(committed))  # type: ignore[arg-type]
    path = f"/api/brands/{payer.brand_id}/claims"
    (claim,) = api.get(path, headers={"Authorization": f"Bearer {token(payer.user_id)}"}).json()
    assert claim["verdict"] == "contradicted"
    assert claim["evidence_url"] == "https://shop.example/"
    stranger = create_user(committed)
    committed.execute("update auth.users set confirmed_at = now() where id = %s", (stranger,))
    response = api.get(path, headers={"Authorization": f"Bearer {token(stranger)}"})
    assert response.status_code == 404


def test_a_word_or_two_is_not_evidence(committed: Connection, payer: Payer) -> None:
    """Found by the independent review: "a" is in almost any passage."""
    site(committed, payer, SITE)
    run = answered(committed, payer)
    checker = FakeChecker(
        [
            Claim(type="other", claim="Shop is the best.", quote="is"),  # Not a quotation.
            Claim(type="location", claim="Shop is in Gulberg.", quote="Shop is in Gulberg"),
        ],
        [Judgment(verdict="contradicted", passage=1, quote="a")],
    )
    check(committed, run, checker, embed, guard(committed))  # type: ignore[arg-type]
    assert claims(committed) == [("Shop is in Gulberg.", "unverifiable", None, False, "judge-1")]


class FailingChecker(FakeChecker):
    def judge(self, claim: str, passages: Sequence[str]) -> tuple[Judgment, Usage]:
        raise ProviderError("provider_timeout", retry=True)


def test_a_failed_judgment_is_not_counted_and_is_tried_again(
    committed: Connection, payer: Payer
) -> None:
    site(committed, payer, SITE)
    run = answered(committed, payer)
    found = [Claim(type="location", claim="Shop is in Gulberg.", quote="Shop is in Gulberg")]
    assert check(committed, run, FailingChecker(found, []), embed, guard(committed)) == 0  # type: ignore[arg-type]
    (counted,) = committed.execute(
        "select count(*) from usage_events where metric = 'accuracy_judgments_per_brand_week' "
        "and released_at is null"
    ).fetchone()  # type: ignore[misc]
    assert counted == 0
    retry = FakeChecker([], [Judgment(verdict="contradicted", passage=1, quote="is in Model Town")])
    assert check(committed, run, retry, embed, guard(committed)) == 1  # type: ignore[arg-type]
    assert claims(committed)[0][1] == "contradicted"


def test_re_runs_and_spot_checks_are_not_read_again(committed: Connection, payer: Payer) -> None:
    run = answered(committed, payer)
    committed.execute("update probe_runs set run_no = 2 where id = %s", (run,))
    checker = FakeChecker([Claim(type="hours", claim="x", quote="Shop opens at 9")], [])
    assert check(committed, run, checker, embed, guard(committed)) == 0  # type: ignore[arg-type]
    assert claims(committed) == []


def test_two_answers_of_one_brand_are_checked_one_after_the_other(
    committed: Connection, payer: Payer, database_url: str
) -> None:
    """Found by the independent review: the claims waiting are the brand's, so two checks at once
    would judge, and pay for, the same claim twice."""
    import threading
    from uuid import uuid5

    site(committed, payer, SITE)
    run = answered(committed, payer)
    key = str(uuid5(payer.brand_id, "accuracy"))
    with psycopg.connect(database_url, autocommit=True) as other:
        other.execute("select pg_advisory_lock(hashtextextended(%s, 0))", (key,))
        checker = FakeChecker(
            [Claim(type="location", claim="Shop is in Gulberg.", quote="Shop is in Gulberg")],
            [Judgment(verdict="contradicted", passage=1, quote="is in Model Town")],
        )
        with psycopg.connect(database_url, autocommit=True) as mine:
            worker = threading.Thread(target=check, args=(mine, run, checker, embed, guard(mine)))
            worker.start()
            worker.join(0.5)
            assert worker.is_alive()  # Waits for the other check of the brand.
            assert claims(committed) == []
            other.execute("select pg_advisory_unlock(hashtextextended(%s, 0))", (key,))
            worker.join(10)
    assert claims(committed)[0][1] == "contradicted"
    assert len(checker.judged) == 1
