"""Convert the SRS Word file to a searchable Markdown copy.

Usage:
    uv run --no-project --with pypandoc_binary --with beautifulsoup4 \
        python scripts/convert_srs.py inputs/<file>.docx docs/srs.md

Pandoc writes tables with multi-line cells as raw HTML. This script turns them
into pipe tables (line breaks become <br>), adds the section numbers that Word
generates, replaces images with a short marker, and drops the generated table
of contents, list of tables and list of figures. It changes no wording.
"""
import re
import sys

import pypandoc
from bs4 import BeautifulSoup

SKIPPED = {"Table of Contents", "List of Tables", "List of Figures"}
FIRST_NUMBERED = "Introduction"
UNNUMBERED = {"References"}


def cell_text(cell):
    for item in cell.find_all("li"):
        item.insert(0, "- ")
        item.append("\n")
    for tag in cell.find_all("strong"):
        if tag.get_text(strip=True):
            tag.insert(0, "**")
            tag.append("**")
    for br in cell.find_all("br"):
        br.replace_with("\n")
    for para in cell.find_all("p"):
        para.append("\n")
    lines = [" ".join(x.split()) for x in cell.get_text().split("\n")]
    return "<br>".join(x for x in lines if x).replace("|", "\\|")


def table_to_pipe(match):
    soup = BeautifulSoup(match.group(0), "html.parser")
    caption = soup.find("caption")
    grid, pending = [], {}
    for tr in soup.find_all("tr"):
        row, col = [], 0
        cells = tr.find_all(["td", "th"], recursive=False)
        while cells or col in pending:
            if col in pending:
                left = pending[col] - 1
                row.append("")
                if left:
                    pending[col] = left
                else:
                    del pending[col]
                col += 1
                continue
            cell = cells.pop(0)
            span = int(cell.get("colspan", 1))
            rows = int(cell.get("rowspan", 1))
            row += [cell_text(cell)] + [""] * (span - 1)
            for i in range(span):
                if rows > 1:
                    pending[col + i] = rows - 1
            col += span
        grid.append(row)
    width = max(map(len, grid))
    grid = [r + [""] * (width - len(r)) for r in grid]
    out = ["| " + " | ".join(r) + " |" for r in grid]
    out.insert(1, "|" + "---|" * width)
    head = [caption.get_text(" ", strip=True), ""] if caption else []
    return "\n".join(head + out)


def clean(md):
    md = re.sub(r"<img\s[^>]*?src=\"([^\"]+)\"[^>]*?/?>", r"[image: \1]", md, flags=re.S)
    md = re.sub(r"<table\b[^>]*>.*?</table>", table_to_pipe, md, flags=re.S)
    md = re.sub(r"</?(span|mark|figure|figcaption|colgroup)\b[^>]*>", "", md)
    md = re.sub(r"^(\|.*)$", lambda m: re.sub(r" {2,}", " ", m.group(1)), md, flags=re.M)
    md = re.sub(r"^\|[ :|-]*-{3}[ :|-]*\|$",
                lambda m: re.sub(r"-{3,}", "---", m.group(0)), md, flags=re.M)

    out, skipping, numbering, count = [], False, False, [0] * 6
    for line in md.split("\n"):
        h = re.match(r"^(#+) (.+)$", line)
        if h:
            level, title = len(h.group(1)), h.group(2).strip()
            if level == 1:
                skipping = title in SKIPPED
                numbering = numbering or title == FIRST_NUMBERED
            if numbering and title not in UNNUMBERED:
                count[level - 1] += 1
                count[level:] = [0] * (6 - level)
                line = f"{h.group(1)} {'.'.join(map(str, count[:level]))} {title}"
        if not skipping:
            out.append(line.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() + "\n"


def main(source, target):
    md = pypandoc.convert_file(source, "gfm", extra_args=["--wrap=none"])
    note = ("<!-- Generated from the Word file in inputs/ by scripts/convert_srs.py. "
            "Do not edit by hand. The Word file is the original; figures are only there. -->\n\n")
    with open(target, "w", encoding="utf-8", newline="\n") as f:
        f.write(note + clean(md))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
