"""The data step: rows from a CSV or the in-app table, validated before any credit is used
(FR-6.3, BR-8, BR-41, FT-20, FT-69, D-101).

A row holds the variable values, one to ten facts separated by semicolons, the "we really serve
this place" tick for location patterns, and optionally an address and a phone number, which are
the only data LocalBusiness schema is built from (FR-6.8). Each row is OK, Rejected (with the
reason) or Duplicate. Kyro never invents a fact, an address or a local detail (BR-41).
"""

import csv
import io
from dataclasses import dataclass, field
from typing import Literal

from kyro_api.text import fold

FACTS = "facts"
SERVES = "serves_place"
OPTIONAL = ("address", "phone")
MAX_ROWS = 200
MAX_CSV_BYTES = 200_000
MAX_FACTS = 10
MAX_FACT_CHARS = 300
MAX_VALUE_CHARS = 100
_YES = frozenset({"yes", "y", "true", "1", "x", "haan", "ji"})
Validation = Literal["ok", "rejected", "duplicate"]


@dataclass
class Row:
    values: dict[str, str]
    facts: list[str]
    serves_place: bool | None = None
    extra: dict[str, str] = field(default_factory=dict)  # Address and phone.
    validation: Validation = "ok"
    reason: str | None = None


class RowsError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def facts_of(text: str) -> list[str]:
    seen: set[str] = set()
    found = []
    for part in text.split(";"):
        fact = " ".join(part.split())
        if fact and fold(fact) not in seen:
            seen.add(fold(fact))
            found.append(fact)
    return found


def columns(variables: list[str], location: bool) -> list[str]:
    """The CSV template's header row (FR-6.3: built from the variables)."""
    return [*variables, FACTS, *([SERVES] if location else []), *OPTIONAL]


def parse_csv(text: str, variables: list[str], location: bool) -> list[Row]:
    """A CSV missing a template column is rejected before any row is validated (FR-6.3)."""
    if len(text.encode("utf-8")) > MAX_CSV_BYTES:
        raise RowsError("csv_too_large", "Use a CSV of at most 200 KB.")
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    header = [fold(name).replace(" ", "_") for name in reader.fieldnames or []]
    required = [*variables, FACTS, *([SERVES] if location else [])]
    missing = [name for name in required if name not in header]
    if missing:
        raise RowsError("missing_columns", "The CSV has no column " + ", ".join(missing) + ".")
    rows: list[Row] = []
    for raw in reader:
        if len(rows) == MAX_ROWS:
            raise RowsError("too_many_rows", f"Use at most {MAX_ROWS} rows in one batch.")
        cells = {fold(k or "").replace(" ", "_"): (v or "") for k, v in raw.items()
                 if not isinstance(v, list)}  # fmt: skip
        if not any(value.strip() for value in cells.values()):
            continue
        rows.append(
            Row(
                values={v: " ".join(cells.get(v, "").split()) for v in variables},
                facts=facts_of(cells.get(FACTS, "")),
                serves_place=fold(cells.get(SERVES, "")) in _YES if location else None,
                extra={k: " ".join(cells.get(k, "").split()) for k in OPTIONAL if cells.get(k)},
            )
        )
    if not rows:
        raise RowsError("no_rows", "The CSV has no rows.")
    return rows


def _reject(row: Row, reason: str, validation: Validation = "rejected") -> None:
    row.validation, row.reason = validation, reason


def validate(rows: list[Row], variables: list[str], location: bool) -> list[Row]:
    """In order; an earlier row wins a duplicate. Returns the same rows, marked."""
    seen_values: dict[tuple[str, ...], int] = {}
    seen_facts: dict[frozenset[str], int] = {}
    for number, row in enumerate(rows, start=1):
        empty = next((v for v in variables if not row.values.get(v)), None)
        long_value = next((v for v in variables if len(row.values.get(v, "")) > MAX_VALUE_CHARS),
                          None)  # fmt: skip
        key = tuple(fold(row.values.get(v, "")) for v in variables)
        facts = frozenset(fold(f) for f in row.facts)
        if empty:
            _reject(row, f"No {empty.replace('_', ' ')}")
        elif long_value:
            _reject(row, f"The {long_value.replace('_', ' ')} is longer than 100 characters")
        elif key in seen_values:
            _reject(row, f"Same as row {seen_values[key]}", "duplicate")
        elif location and not row.serves_place:
            _reject(row, "Not marked as a place you really serve")
        elif not row.facts:
            _reject(row, "No unique data: add at least one real fact for this page")
        elif len(row.facts) > MAX_FACTS:
            _reject(row, f"At most {MAX_FACTS} facts a row")
        elif any(len(f) > MAX_FACT_CHARS for f in row.facts):
            _reject(row, "A fact is longer than 300 characters")
        elif facts in seen_facts:
            _reject(row, f"Same facts as row {seen_facts[facts]}: only the name changes")
        else:
            row.validation, row.reason = "ok", None
        seen_values.setdefault(key, number)
        if row.validation == "ok":
            seen_facts.setdefault(facts, number)
    return rows
