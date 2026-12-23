"""Pattern detection from tracked prompts (FR-6.1, FT-40, FT-68, D-101)."""

from kyro_api.page_builder.patterns import Prompt, covered, detect, priority, slugify


def prompts(*texts: str) -> list[Prompt]:
    return [Prompt(str(i), text) for i, text in enumerate(texts)]


def test_three_city_variants_make_one_pattern() -> None:
    """FT-40: "plumber in Lahore/Karachi/Islamabad" gives a pattern with a city variable."""
    found = detect(prompts(
        "Plumber in Lahore", "plumber in Karachi?", "Plumber in Islamabad", "best cafe in town",
    ))  # fmt: skip
    assert [p.name for p in found] == ["plumber in {city}"]
    pattern = found[0]
    assert pattern.variables == ["city"] and pattern.location
    assert sorted(v[0] for v in pattern.values.values()) == ["islamabad", "karachi", "lahore"]
    assert pattern.example == "Plumber in Lahore"
    assert pattern.key == "pattern:plumber in {}"


def test_two_similar_prompts_propose_nothing() -> None:
    """FR-6.1: fewer than three similar prompts propose no pattern."""
    assert detect(prompts("reply to an FBR notice", "reply to an FBR notice quickly",
                          "how to reply to FBR")) == []  # fmt: skip
    assert detect(prompts("plumber in Lahore", "plumber in Karachi")) == []


def test_the_same_prompt_twice_counts_once() -> None:
    assert detect(prompts("plumber in Lahore", "plumber in lahore", "plumber in Karachi")) == []


def test_two_variables_and_their_names() -> None:
    found = detect(prompts(
        "tax filing for freelancers in Lahore",
        "tax filing for importers in Lahore",
        "audit help for importers in Lahore",
        "audit help for salaried individuals in Lahore",
    ))  # fmt: skip
    assert [p.name for p in found] == ["{service} for {audience} in lahore"]
    assert len(found[0].prompts) == 4 and not found[0].location


def test_area_names_and_multi_word_values() -> None:
    found = detect(prompts(
        "audit services in Gulberg, Lahore", "audit services in DHA, Lahore",
        "audit services in Johar Town, Lahore", "audit services in Model Town, Lahore",
    ))  # fmt: skip
    assert [p.name for p in found] == ["audit services in {area} lahore"]
    assert found[0].location


def test_a_frame_needs_enough_fixed_words() -> None:
    """ "{x} in {y}" has one fixed word: too loose to template."""
    assert detect(prompts("plumber in Lahore", "dentist in Karachi", "lawyer in Multan")) == []


def test_a_smaller_pattern_inside_a_bigger_one_is_left_out() -> None:
    found = detect(prompts(
        "tax filing for freelancers in Lahore", "tax filing for importers in Lahore",
        "tax filing for doctors in Lahore", "tax filing for teachers in Lahore",
    ))  # fmt: skip
    assert [p.name for p in found] == ["tax filing for {audience} in lahore"]


def test_existing_pages_and_priority() -> None:
    pattern = detect(prompts("plumber in Lahore", "plumber in Karachi", "plumber in Multan"))[0]
    paths = ["/plumber-lahore", "/services/plumbers-in-karachi/", "/about-multan", "/multani"]
    assert covered(pattern, paths) == 2  # A page about Multan that is not about plumbers: no.
    assert priority(6, 1, 10, 0, 6) == "high"
    assert priority(6, None, 0, 0, 6) == "medium"  # No evidence: never above Medium (BR-35).
    assert priority(6, 6, 10, 0, 6) == "medium"
    assert priority(3, 0, 10, 0, 3) == "medium"
    assert priority(6, 0, 10, 4, 6) == "low"  # The site already has most of these pages.
    assert slugify("Johar Town, Lahore!") == "johar-town-lahore"
