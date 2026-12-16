"""Check that every requirement, rule, screen and test ID in the SRS is mapped.

Usage: python scripts/check_plan_coverage.py
Exits with status 1 and lists the missing IDs if the plan or test status has gaps.
Only IDs in the first column of a table count as mapped: a passing mention does not.
"""
import re
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
EXPECTED = {
    "IMPLEMENTATION_PLAN.md": [r"FR-\d+\.\d+", r"BR-\d+", r"UC-\d+", r"S-\d+", r"API-\d+", r"NFR-\d+"],
    "TEST_STATUS.md": [r"UT-\d+", r"FT-\d+", r"BR-T\d+", r"IT-\d+", r"NF-\d+"],
}


def main():
    srs = (DOCS / "srs.md").read_text(encoding="utf-8")
    failed = False
    for name, patterns in EXPECTED.items():
        text = (DOCS / name).read_text(encoding="utf-8")
        first_cells = "\n".join(re.findall(r"^\| *([^|]+?) *\|", text, re.M))
        for pattern in patterns:
            regex = re.compile(r"(?<![\w-])" + pattern + r"(?![\w.]*\d)")
            wanted, found = set(regex.findall(srs)), set(regex.findall(first_cells))
            missing, unknown = sorted(wanted - found), sorted(found - wanted)
            failed = failed or bool(missing or unknown or not wanted)
            print(f"{name}: {pattern}: {len(wanted & found)}/{len(wanted)}"
                  + (f" MISSING {missing}" if missing else "")
                  + (f" NOT IN SRS {unknown}" if unknown else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
