"""Reddit reply drafts and their live checks (FR-7.8, BR-25, BR-38, BR-39, FT-89, D-090)."""

from uuid import uuid4

import pytest
from kyro_api.improve.pack import Evidence
from kyro_api.offsite.drafting import BrandFacts, ready
from kyro_api.offsite.replies import based_on_title, reply, reply_checks

BRAND = BrandFacts("Zafar & Co. Accountants", "chartered accountants", "Lahore", "Pakistan",
                   "zafar.example")  # fmt: skip
FACT = "We handle statutory audit and tax filing for private limited companies in Lahore."
EVIDENCE = [Evidence(uuid4(), "crawled", FACT, None)]


def checks(body: str, others: tuple[str, ...] = ()) -> dict[str, bool]:
    return {c.id: c.passed for c in reply_checks(body, EVIDENCE, BRAND, [], others)}


@pytest.mark.parametrize("language", ["en", "ur-Latn", "ur"])
def test_a_reply_from_facts_passes_every_check(language: str) -> None:
    body = reply(BRAND, [FACT], language)  # type: ignore[arg-type]
    assert body.splitlines()[0].startswith(("Disclosure", "\u0627\u0639\u0644\u0627\u0646"))
    found = checks(body)
    assert all(found.values()), found
    assert ready(reply_checks(body, EVIDENCE, BRAND, [], []))


def test_without_facts_the_owner_writes_the_answer() -> None:
    body = reply(BRAND, [], "en")
    assert "[ADD YOUR ANSWER FROM YOUR OWN EXPERIENCE]" in body
    assert checks(body)["placeholders"] is False


def test_each_rule_is_checked() -> None:
    good = reply(BRAND, [FACT], "en")
    assert checks(good.replace("Disclosure: I work with", "Try"))["disclosure"] is False
    assert checks("I am not affiliated with anyone.\n\n" + good)["disclosure"] is False
    assert checks(good.replace("Zafar & Co. Accountants", "a firm"))["disclosure"] is False
    for link in ("bit.ly/x", "zafar.shop", "zafarco.ae/fees", "x.biz", "zafar dot com",
                 "zafar (dot) pk", "[fees](https://x.example)"):  # fmt: skip
        assert checks(f"{good}\n\nSee {link}")["link"] is False, link
    assert checks(good.replace("here.", "here, e.g. on fees."))["link"] is True
    assert checks(good + "\n\nSee zafar.example/fees")["link"] is False
    assert checks(good + "\n\nhttps://example.org")["link"] is False
    assert checks(good + "\n\nWe have 500 happy clients.")["facts"] is False
    assert checks(good + "\n\nThe best firm in town.")["claims"] is False
    assert checks("Disclosure: hi")["length"] is False
    assert checks(good, others=(good,))["duplicate"] is False
    assert checks(good, others=("Disclosure: something else entirely, for a thread.",))["duplicate"]


def test_a_short_paste_is_not_a_comment() -> None:
    assert based_on_title("") and based_on_title("ok thanks")
    assert not based_on_title("Has anyone used a chartered accountant in Gulberg for audit?")
