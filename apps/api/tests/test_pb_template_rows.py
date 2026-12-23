"""The template and the data step (FR-6.2, FR-6.3, BR-41, FT-20, FT-40, FT-69, D-101)."""

import pytest
from kyro_api.page_builder import rows as data
from kyro_api.page_builder import template as t
from kyro_api.page_builder.patterns import Prompt, detect


def city_pattern() -> t.Pattern:
    texts = ("Plumber in Lahore", "Plumber in Karachi", "Plumber in Multan")
    return detect([Prompt(str(i), text) for i, text in enumerate(texts)])[0]


def test_the_draft_marks_every_variable_and_opens_with_the_answer() -> None:
    """FT-40: the template holds each variable as a marked placeholder."""
    body, slug = t.draft(city_pattern())
    assert body.title == "Plumber in {{ city }}"
    assert slug == "plumber-in-{city}"
    assert "{{ city }}" in body.facts_heading and body.faq
    t.check(body, slug, ["city"])  # The draft passes its own check.


def test_a_template_must_keep_its_variables_and_only_placeholders() -> None:
    body, slug = t.draft(city_pattern())
    with pytest.raises(t.TemplateError) as lost:
        t.check(body.model_copy(update={"title": "Plumber near you"}), slug, ["city"])
    assert lost.value.code == "variable_missing"
    with pytest.raises(t.TemplateError) as none:
        t.check(body, slug, [])
    assert none.value.code == "no_variable"  # FR-6.2: a pattern with no variable.
    for bad in ("{% for x in y %}{% endfor %}", "{{ city.upper() }}", "{{ city | e }}", "{# x #}"):
        with pytest.raises(t.TemplateError):
            t.check(body.model_copy(update={"hub_title": bad}), slug, ["city"])
    with pytest.raises(t.TemplateError) as unknown:
        t.check(body.model_copy(update={"hub_title": "{{ price }}"}), slug, ["city"])
    assert unknown.value.code == "unknown_variable"
    for wrong in ("plumber-in", "{city}", "plumber-{city}-{city}", "Plumber-{city}"):
        with pytest.raises(t.TemplateError):
            t.check(body, wrong, ["city"])


def test_values_are_escaped_and_slugs_are_safe() -> None:
    values = {"city": "<script>alert(1)</script> & DHA", "brand": "Zafar & Co."}
    html = t.fill("Plumber in {{ city }} | {{brand}}", values, html=True)
    assert "<script>" not in html and "&lt;script&gt;" in html and "&amp; DHA" in html
    assert t.fill("Plumber in {{ city }}", {"city": "<b>"}, html=False) == "Plumber in <b>"
    fixed = t.fill("<img src=x onerror=alert(1)> in {{ city }}", {"city": "Lahore"}, html=True)
    assert fixed == "&lt;img src=x onerror=alert(1)&gt; in Lahore"  # The owner's text too.
    assert t.slug("plumber-in-{city}", {"city": "Johar Town, Lahore"}) == (
        "plumber-in-johar-town-lahore"
    )
    matcher = t.slug_matcher("plumber-in-{city}")
    assert matcher.search("/services/plumber-in-johar-town/")
    assert matcher.search("/plumber-in-dha")
    assert not matcher.search("/plumber-in-") and not matcher.search("/blog/plumber-in-dha/x")


def test_a_csv_missing_a_column_is_refused_before_validation() -> None:
    with pytest.raises(data.RowsError) as missing:
        data.parse_csv("city\nLahore\n", ["city"], location=True)
    assert missing.value.code == "missing_columns"
    assert "facts" in missing.value.message and "serves_place" in missing.value.message
    assert data.columns(["city"], True) == ["city", "facts", "serves_place", "address", "phone"]


def test_twenty_rows_with_two_thin_ones_give_eighteen_pages() -> None:
    """FT-20 and the FR-6.3 acceptance case: 2 rows without unique data are rejected."""
    lines = ["Area,Facts,Serves place"]
    for i in range(20):
        facts = "" if i in (4, 11) else f"Office {i} near the market; Visits on day {i}"
        lines.append(f"Area {i},{facts},yes")
    rows = data.validate(data.parse_csv("\n".join(lines), ["area"], True), ["area"], True)
    assert sum(r.validation == "ok" for r in rows) == 18
    assert [r.reason for r in rows if r.validation != "ok"] == [
        "No unique data: add at least one real fact for this page"
    ] * 2


def test_duplicates_thin_rows_and_unticked_places() -> None:
    """FT-69 and BR-41: duplicates, rows that only change a name, and places not served."""
    text = (
        "city,facts,serves_place,address\n"
        "Lahore,Office in Gulberg; Same-day visits,yes,12 Main Boulevard\n"
        "lahore,Something else,yes,\n"
        "Karachi,Same-day visits; office in gulberg,yes,\n"
        "Multan,Visits by arrangement,no,\n"
        "Quetta,,yes,\n"
        ",A fact,yes,\n"
        "Sialkot,Visits by arrangement,haan,\n"
    )
    rows = data.validate(data.parse_csv(text, ["city"], True), ["city"], True)
    assert [(r.validation, r.reason) for r in rows] == [
        ("ok", None),
        ("duplicate", "Same as row 1"),
        ("rejected", "Same facts as row 1: only the name changes"),
        ("rejected", "Not marked as a place you really serve"),
        ("rejected", "No unique data: add at least one real fact for this page"),
        ("rejected", "No city"),
        ("ok", None),
    ]
    assert rows[0].extra == {"address": "12 Main Boulevard"}
    assert rows[0].facts == ["Office in Gulberg", "Same-day visits"]


def test_limits_on_size() -> None:
    with pytest.raises(data.RowsError):
        data.parse_csv("city,facts\n" + "x" * data.MAX_CSV_BYTES, ["city"], False)
    many = "city,facts\n" + "".join(f"c{i},f{i}\n" for i in range(data.MAX_ROWS + 1))
    with pytest.raises(data.RowsError) as too_many:
        data.parse_csv(many, ["city"], False)
    assert too_many.value.code == "too_many_rows"
    eleven = "; ".join(f"fact {i}" for i in range(11))
    rows = data.validate([data.Row({"city": "A"}, data.facts_of(eleven))], ["city"], False)
    assert rows[0].reason == "At most 10 facts a row"
