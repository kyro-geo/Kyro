"""Page diagnosis and task routing on made-up pages (FR-4.1, FR-4.10, Algorithms 8 and 9, FT-25,
FT-26, UT-18, BR-35, BR-43). Vectors are unit axes, so similarities are exact."""

from uuid import UUID, uuid4

import pytest
from kyro_api.improve.diagnose import (
    COVERS,
    LostPrompt,
    PageData,
    PassageData,
    coverages,
    findings,
    plan,
)

DIM = 8
LONG = " ".join(["word"] * 320)


def axis(i: int, wobble: float = 0.0) -> list[float]:
    vector = [0.0] * DIM
    vector[i] = 1.0
    if wobble:
        vector[(i + 1) % DIM] = wobble
        norm = (1 + wobble**2) ** 0.5
        vector = [v / norm for v in vector]
    return vector


def page(
    text: str = LONG,
    *,
    flags: dict[str, object] | None = None,
    status: int = 200,
    lead: str = "We audit private companies in Lahore within four weeks for a fixed fee.",
    vectors: tuple[list[float], ...] = (),
    questions: tuple[tuple[str, str], ...] = (("Q?", "A."),),
) -> PageData:
    page_id = uuid4()
    passages = [PassageData(uuid4(), ("Audit",), lead, vectors[0] if vectors else axis(7))]
    passages += [PassageData(uuid4(), ("Audit", "More"), "More text.", v) for v in vectors[1:]]
    return PageData(
        id=page_id, url=f"https://shop.example/{page_id}", title="Audit", text=text,
        http_status=status, word_count=len(text.split()), flags=flags or {}, passages=passages,
        questions=questions,
    )  # fmt: skip


def failing(found: list) -> set[str]:  # type: ignore[type-arg]
    return {f.id for f in found if not f.passed}


def test_a_javascript_only_page_with_a_robots_block_raises_blocking_flags() -> None:
    """FT-25 and UT-18: both eligibility flags, each a High technical task, no credits used."""
    bad = page(flags={"needs_javascript": True, "noindex": True})
    found = findings(bad)
    assert {"javascript", "robots"} <= failing(found)
    assert all(f.blocking for f in found if f.id in ("javascript", "robots"))
    tasks = plan([bad], [], {})
    assert {(t.kind, t.priority, t.module) for t in tasks} == {
        ("technical", "high", "improve_pages")
    }
    assert {t.dedupe_key for t in tasks} == {f"fix:{bad.id}:javascript", f"fix:{bad.id}:robots"}
    assert all(t.why and t.why[0] for t in tasks)


def test_a_page_without_a_short_summary_raises_the_answer_first_flag() -> None:
    """FR-4.10: the answer-first check, tier 3."""
    found = findings(page(lead="Welcome."))
    flag = next(f for f in found if f.id == "answer_first")
    assert (flag.passed, flag.tier) == (False, 3)


def test_specifics_and_vague_wording_are_tiers_2_and_4() -> None:
    vague = page("We do audits for many companies. Call us to know more. " + LONG)
    found = {f.id: f for f in findings(vague)}
    assert (found["specifics"].passed, found["specifics"].tier) == (False, 2)
    assert (found["wording"].passed, found["wording"].tier) == (False, 4)
    assert "many companies" in found["wording"].detail
    exact = {f.id: f for f in findings(page("Fees start at Rs 25,000 and take 3 weeks. " + LONG))}
    assert exact["specifics"].passed and exact["wording"].passed


def test_an_error_page_and_a_blocked_site_are_not_readable() -> None:
    assert "reachable" in failing(findings(page(status=404)))
    assert "robots" in failing(findings(page(), site_blocked=True))


def test_the_best_passage_on_any_page_covers_a_question() -> None:
    first, second = page(vectors=(axis(0),)), page(vectors=(axis(1), axis(2)))
    question = uuid4()
    found = coverages([first, second], [(question, axis(2))], [axis(2, 0.2)])[question]
    assert found.page_id == second.id and found.passage_id == second.passages[1].id
    assert found.similarity == pytest.approx(1.0) and found.covers
    assert found.competitor_similarity == pytest.approx(0.9806, abs=1e-3)


def lost(i: int = 0) -> LostPrompt:
    return LostPrompt(UUID(int=i + 1), f"question {i}", answers=3, named_instead=("Rival",))


def test_four_kinds_of_task_with_three_priorities() -> None:
    """FT-26: a site with weak passages and an uncovered topic gets technical, structural,
    rewrite and content-gap tasks, labelled High, Medium and Low."""
    blocked = page(flags={"needs_javascript": True}, vectors=(axis(5),))
    weak = page("We do audits for many companies. " + LONG, lead="Hi.", questions=(),
                vectors=(axis(0),))  # fmt: skip
    fine = page("Fees from Rs 9,000 in 2 weeks. " + LONG, vectors=(axis(1),))
    middle = page("Fees from Rs 9,000 in 2 weeks. " + LONG, lead="Hi.", vectors=(axis(3),))
    prompts = [lost(0), lost(1), lost(2), lost(3)]
    vectors = [(prompts[0].id, axis(0)), (prompts[1].id, axis(1)), (prompts[2].id, axis(2)),
               (prompts[3].id, axis(3))]  # fmt: skip
    tasks = plan([blocked, weak, fine, middle], prompts,
                 coverages([blocked, weak, fine, middle], vectors))  # fmt: skip
    kinds = {t.kind for t in tasks}
    assert kinds == {"technical", "structural", "rewrite", "content_gap"}
    content = [t for t in tasks if t.kind in ("structural", "rewrite")]
    assert [t.page_id for t in content] == [weak.id, middle.id, fine.id]  # by deficit x relevance
    assert [t.priority for t in content] == ["high", "medium", "low"]
    gap = next(t for t in tasks if t.kind == "content_gap")
    assert (gap.module, gap.prompt_id) == ("blog_writer", prompts[2].id)
    assert all("Named instead: Rival" in t.why[0] for t in content)


def test_a_question_no_page_covers_goes_to_blog_writer() -> None:
    only = page(vectors=(axis(0, 3.0),))
    prompt = lost()
    found = coverages([only], [(prompt.id, axis(1))])
    assert found[prompt.id].similarity >= COVERS  # The wobble points at axis 1.
    far = coverages([page(vectors=(axis(4),))], [(prompt.id, axis(1))])
    tasks = plan([page(vectors=(axis(4),))], [prompt], far)
    assert [t.module for t in tasks] == ["blog_writer"]


def test_no_task_promises_a_gain() -> None:
    """BR-27: no projected points or traffic in any task text."""
    weak, prompt = page(lead="Hi.", vectors=(axis(0),)), lost()
    tasks = plan([weak], [prompt], coverages([weak], [(prompt.id, axis(0))]))
    assert [t.kind for t in tasks] == ["structural"]
    text = " ".join(" ".join([t.title, *t.why]) for t in tasks)
    assert "pts" not in text and "%" not in text and "traffic" not in text.lower()
