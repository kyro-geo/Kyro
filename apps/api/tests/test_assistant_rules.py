"""What the assistant refuses to say, and what never reaches a model
(BR-27, BR-33, FT-75, D-120)."""

import pytest
from kyro_api.assistant import rules

FACTS = {
    "score": {"index": 31, "band": "24 to 39", "week_starting": "21 December 2026"},
    "readiness": 57.5,
    "fees": "Rs 15,000",
}


@pytest.mark.parametrize("question", [
    "Can you promise?", "Do you guarantee the first place?", "Will this bring me more customers?",
    "will my site rank after this fix", "Is this guaranteed to work?",
])  # fmt: skip
def test_promises_are_declined_without_a_model(question: str) -> None:
    assert rules.asks_for_promise(question)


@pytest.mark.parametrize("question", [
    "Did my changes work?", "What should I fix first?", "Is there a money-back guarantee?",
    "Will it cost more credits?", "How many customers does the page mention?",
])  # fmt: skip
def test_other_questions_are_not(question: str) -> None:
    assert not rules.asks_for_promise(question)


@pytest.mark.parametrize("question", [
    "I want to talk to a human", "Can I speak with someone please?", "give me a real person",
    "How do I contact support?",
])  # fmt: skip
def test_a_wish_for_a_person_is_heard(question: str) -> None:
    assert rules.asks_for_person(question)


@pytest.mark.parametrize("question", [
    "Why do people not find my team page?", "What is my score?", "Which agent reads my site?",
])  # fmt: skip
def test_and_not_imagined(question: str) -> None:
    assert not rules.asks_for_person(question)


@pytest.mark.parametrize("answer", [
    "Your index is 31, with a 95% band of 24 to 39.",
    "Your index is 31 of 100 for the week of 21 December 2026.",
    "Your readiness is 57.50 and the fee is Rs 15000.",
    "آپ کا سکور ۳۱ ہے",
    "Kyro cannot guarantee a place in an answer.",
    "You should improve the fees page first.",
])  # fmt: skip
def test_an_answer_from_the_data_is_shown(answer: str) -> None:
    assert rules.refuse(answer, FACTS) is None


@pytest.mark.parametrize(("answer", "why"), [
    ("Your index is 32.", "number"),
    ("Your index went up by 7 points.", "number"),
    ("آپ کا سکور ۴۲ ہے", "number"),
    ("Fix this and your score will increase.", "forecast"),
    ("Your score is higher because of your change.", "forecast"),
    ("This is guaranteed to work.", "forecast"),
    ("See https://example.com.", "markup"),
    ("<b>31</b>", "markup"),
    ("[here](/results)", "markup"),
    ("  ", "empty"),
])  # fmt: skip
def test_an_answer_that_goes_past_the_data_is_not(answer: str, why: str) -> None:
    assert rules.refuse(answer, FACTS) == why
