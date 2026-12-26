"""Split the ATBU staff rules (text PDFs) into clauses, losing and changing nothing.

    .venv\\Scripts\\python.exe src\\clauses.py

Reads data/raw/cos-*.pdf listed in data/manifest.csv. Writes, on this laptop only:
    data/processed/clauses.jsonl    one record per clause, exact wording
    data/processed/check.md         automatic checks and what a person still has to check
Then src/review_page.py makes the page used to check numbers against the PDF.

Layout this relies on: "CHAPTER n", then lettered sections at the left margin ("A. Leave Year"),
then items such as (a), i. or (1). Printed labels are kept even when the document numbers wrongly.
"""
import csv
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
MARGIN_X = (100, 125)      # where section letters are printed, in points
WIDE_MARGIN_X = 150        # a few are further right; accepted only if bold and the next letter due
COLUMN_GAP = 18            # a wider gap than this between words means table columns
MAX_CHARS = 1800           # longer clauses are split at their next level of items
# Some tables run past the page edge. PyMuPDF silently drops that text unless
# both this flag is cleared and an unlimited clip area is given.
KEEP_ALL = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_MEDIABOX_CLIP
SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
PLAIN = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
MAX_LEAD_IN = 600
ROMAN = re.compile(r"^(?=[ivxl])x{0,3}(ix|iv|v?i{0,3})$")


@dataclass
class Row:
    page: int
    x: float
    text: str
    bold: bool             # first word is bold
    gap: float             # space after the first word
    columns: int           # number of wide gaps
    off_page: bool = False # some of it lies past the page edge, so a reader of the PDF cannot see it


def read_rows(pdf):
    """Every printed line, top to bottom, without the page number."""
    rows = []
    for page in pymupdf.open(pdf):
        words = []
        for block in page.get_text("rawdict", flags=KEEP_ALL, clip=pymupdf.INFINITE_RECT())["blocks"]:
            for line in block.get("lines", []):
                chars = [ch for span in line["spans"] if not span["flags"] & 1 for ch in span["chars"]]
                baseline = chars[0]["origin"][1] if chars else None
                for span in line["spans"]:
                    bold, word = "Bold" in span["font"], None
                    raised = span["flags"] & 1      # "2" + small raised "1" is a 2-1 degree, never 21
                    for ch in span["chars"]:
                        x0, y0, x1, y1 = ch["bbox"]
                        if ch["c"].isspace():
                            word = None
                            continue
                        if word is None:
                            word = {"x0": x0, "x1": x1, "b": bold, "t": "",
                                    "y": baseline if raised and baseline else ch["origin"][1]}
                            words.append(word)
                        word["t"] += ch["c"].translate(SUPERSCRIPT) if raised else ch["c"]
                        word["x1"] = x1
        lines = []
        for w in sorted(words, key=lambda w: (w["y"], w["x0"])):
            if lines and abs(lines[-1][0]["y"] - w["y"]) <= 3:
                lines[-1].append(w)
            else:
                lines.append([w])
        page_rows = []
        for line in lines:
            line.sort(key=lambda w: w["x0"])
            # A word can be cut in two where the type changes; join pieces that touch.
            joined = [dict(line[0])]
            for w in line[1:]:
                if w["x0"] - joined[-1]["x1"] < 1:
                    joined[-1]["t"] += w["t"]
                    joined[-1]["x1"] = w["x1"]
                else:
                    joined.append(dict(w))
            gaps = [b["x0"] - a["x1"] for a, b in zip(joined, joined[1:])]
            text = joined[0]["t"] + "".join(("   " if g > COLUMN_GAP and i else " ") + w["t"]
                                            for i, (g, w) in enumerate(zip(gaps, joined[1:])))
            page_rows.append(Row(page.number + 1, joined[0]["x0"], text, joined[0]["b"],
                                 gaps[0] if gaps else 0, sum(g > COLUMN_GAP for g in gaps[1:]),
                                 joined[-1]["x1"] > page.rect.x1 + 1))
        if page_rows and page_rows[0].text == str(page.number + 1):
            page_rows.pop(0)
        rows += page_rows
    return rows


def section_letter(row, expected):
    """The letter if this line starts a section, else None."""
    if not MARGIN_X[0] <= row.x <= WIDE_MARGIN_X:
        return None
    m = re.match(r"^(\(?)([A-Z])([.)]*)(\s|$)", row.text)
    if not m:
        return None
    marked = bool(m[3]) or row.gap > 6
    if row.x > MARGIN_X[1]:
        return m[2] if marked and row.bold and m[2] == expected else None
    return m[2] if marked and (row.bold or m[2] == expected) else None


def item_marker(row):
    """(style, [possible values]) if this line starts with an item marker such as (a), iv. or 3)."""
    m = re.match(r"^(\(?)([A-Za-z]{1,6}|\d{1,2})([.)]+)(?=\s|$|[A-Z])", row.text) or \
        re.match(r"^(\(?)([ivx]{1,5})()(?=\s)", row.text)
    if not m:
        return []
    shape, token, out = ("(" if m[1] else "") + "x", m[2], []
    if token.isdigit():
        out.append((shape + "1", int(token)))
    elif token.islower():
        if ROMAN.match(token):
            out.append((shape + "i", roman(token)))
        if len(token) == 1:
            out.append((shape + "a", ord(token) - 96))
    return out


def roman(s):
    values = {"i": 1, "v": 5, "x": 10, "l": 50}
    nums = [values[c] for c in s.lower()]
    return sum(-n if n < m else n for n, m in zip(nums, nums[1:] + [0]))


def split_items(rows):
    """Cut rows at the first list found in them: [(label or None, rows), ...], or None if no list."""
    for start, row in enumerate(rows[1:], 1):
        first = [(s, v) for s, v in item_marker(row) if v == 1]
        if first:
            break
    else:
        return None
    # "(i)" starts a roman list; a single "(a)" is alphabetic. Value 1 settles which.
    style, last = first[0]
    cuts = [start]
    for i in range(start + 1, len(rows)):
        for s, v in item_marker(rows[i]):
            if s == style and last < v <= last + 2:
                cuts.append(i)
                last = v
                break
    if len(cuts) < 2:
        return None
    parts = [(None, rows[:start])]
    for a, b in zip(cuts, cuts[1:] + [len(rows)]):
        parts.append((re.match(r"^\(?\w+[.)]*", rows[a].text)[0].strip("().").lower(), rows[a:b]))
    return parts


def split_long(rows, path, lead_in=""):
    """Return [(path, lead-in, rows)] with long clauses cut at their items, then at page ends.

    The lead-in is the wording an item depends on, such as "Leave may be granted provided that:".
    """
    if len(text_of(rows)) <= MAX_CHARS:
        return [(path, lead_in, rows)]
    parts = split_items(rows)
    if not parts:
        return split_pages(rows, path, lead_in)
    out = split_pages(parts[0][1], path, lead_in)
    own = text_of(parts[0][1])
    below = "\n".join(t for t in (lead_in, own if len(own) <= MAX_LEAD_IN else "") if t)
    for label, part in parts[1:]:
        out += split_long(part, f"{path}({label})", below)
    return out


def split_pages(rows, path, lead_in):
    pages = sorted({r.page for r in rows})
    if len(text_of(rows)) <= MAX_CHARS or len(pages) == 1:
        return [(path, lead_in, rows)]
    return [(f"{path} p{p}", lead_in, [r for r in rows if r.page == p]) for p in pages]


def text_of(rows):
    return "\n".join(r.text for r in rows)


def kind_of(rows):
    if sum(r.columns >= 1 for r in rows) >= 3:
        return "table"
    # A lone short line that ends without a full stop only introduces what follows it.
    if len(rows) == 1 and len(rows[0].text) < 90 and rows[0].text[-1] not in ".;" and rows[0].bold:
        return "heading"
    return "clause"


def split_document(rows):
    """Return (clauses, structure words, notes). Each clause: dict without document details."""
    clauses, structure, notes = [], [], []
    chapter = {"no": "", "title": "Front page"}
    current, sections = [], []        # rows of the open section; finished (chapter, letter, rows)
    letter, expected, in_appendix = None, None, False

    def close():
        nonlocal current
        if current:
            sections.append((dict(chapter), letter, current))
        current = []

    i = 0
    while i < len(rows):
        row = rows[i]
        head = re.match(r"^(CHAPTER)\s+(\d+)$|^(APPENDIX)\s+([IVX]+\s*(?:\(?[A-Z]\)?)?)\.?$", row.text)
        if head:
            close()
            in_appendix = bool(head[3])
            chapter = {"no": head[2] or "App. " + head[4].replace(" ", ""), "title": ""}
            letter, expected = None, "A"
            structure.append(row)
            i += 1
            if not in_appendix:       # the title may run over more than one bold line
                while i < len(rows) and rows[i].bold and not section_letter(rows[i], "A"):
                    chapter["title"] += " " + rows[i].text
                    structure.append(rows[i])
                    i += 1
                chapter["title"] = re.sub(r"^\s*\d+\.\s*", "", chapter["title"]).strip()
                if not chapter["title"]:
                    notes.append(f"p{row.page}: chapter {chapter['no']} has no title")
            continue
        if in_appendix:
            m = re.match(r"^([IVXL]+)\.\s*[A-Z]", row.text) if row.bold else None
            if m:
                close()
                letter = m[1]
            elif current and current[-1].page != row.page and letter is None:
                close()
        else:
            found = section_letter(row, expected)
            if found:
                close()
                if found != expected:
                    notes.append(f"p{row.page}: chapter {chapter['no']} section {found} is printed where "
                                 f"{expected} was expected")
                letter, expected = found, chr(ord(found) + 1)
        current.append(row)
        i += 1
    close()

    seen = Counter()
    for chap, letter, part in sections:
        base = chap["no"] + (("." if chap["no"] else "") + letter if letter else "")
        title = ""
        if letter:
            title = re.sub(r"^\(?[A-Z]+\)?[.)]*\s*", "", part[0].text).strip()
            title = title if len(title) <= 90 else title[:87] + "..."
        for path, lead_in, piece in split_long(part, base or "front"):
            seen[path] += 1
            if seen[path] > 1:
                notes.append(f"p{piece[0].page}: label {path} is printed more than once")
                path = f"{path} #{seen[path]}"
            clauses.append({"section": path, "chapter": chap["no"], "chapter_title": chap["title"],
                            "section_title": title, "lead_in": lead_in, "page_start": piece[0].page, "page_end": piece[-1].page,
                            "kind": kind_of(piece), "off_page": any(r.off_page for r in piece), "text": text_of(piece)})
    return clauses, structure, notes


def tokens(text):
    return text.split()


NUMBER = re.compile(r"\d[\d,./]*\d|\d")


def poppler_pages(pdf, pages):
    """The text of each page read by a second, independent program (pdftotext)."""
    out = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"], capture_output=True).stdout
    return out.decode("utf-8", "replace").split("\f")[:pages]


def letters(text):
    """Letters and digits only, so spacing, quote marks and raised digits do not count as differences."""
    return Counter(ch for ch in text.translate(PLAIN).lower() if ch.isascii() and ch.isalnum())


def check_document(pdf, rows, clauses, structure):
    """Return (every word kept once?, pages where the second program read different text)."""
    source = Counter(t for r in rows for t in tokens(r.text))
    kept = Counter(t for c in clauses for t in tokens(c["text"]))
    kept.update(t for r in structure for t in tokens(r.text))
    differ = []
    for n, other in enumerate(poppler_pages(pdf, rows[-1].page), 1):
        ours = "\n".join(r.text for r in rows if r.page == n)
        gaps = []
        for name, read in (("number", lambda t: Counter(NUMBER.findall(t.translate(PLAIN)))), ("letter", letters)):
            a, b = read(ours), read(other)
            for digit in ([str(n)] if name == "number" else str(n)):
                b[digit] -= 1        # the printed page number, which read_rows leaves out
            if +a != +b:
                gaps.append(f"{name}s only in ours {''.join(f' {k}' for k in sorted((a - b).elements())) or ' none'}; "
                            f"only in the other {''.join(f' {k}' for k in sorted((b - a).elements())) or ' none'}")
        if gaps:
            differ.append((n, " | ".join(gaps)))
    return source == kept, differ


def main():
    out_dir = ROOT / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "data" / "manifest.csv", encoding="utf-8") as f:
        documents = [d for d in csv.DictReader(f) if d["doc_id"].startswith("cos-")]
    records, report, ok = [], ["# Clause checks", "", "Made by `src/clauses.py`. Stays on this laptop.", ""], True
    for doc in documents:
        pdf = ROOT / "data" / "raw" / f"{doc['doc_id']}.pdf"
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != doc["sha256"]:
            sys.exit(f"{pdf.name} does not match its checksum in data/manifest.csv")
        rows = read_rows(pdf)
        clauses, structure, notes = split_document(rows)
        complete, differ = check_document(pdf, rows, clauses, structure)
        ok &= complete
        for c in clauses:
            records.append({"id": f"{doc['doc_id']}:{c['section']}", "doc_id": doc["doc_id"],
                            "version": doc["version"], "staff_group": doc["staff_group"],
                            "in_force": doc["in_force"], **c, "checked_by_person": False})
        size = sorted(len(c["text"]) for c in clauses)
        report += [f"## {doc['doc_id']}", "",
                   f"- Clauses: {len(clauses)}; characters: median {size[len(size) // 2]}, longest {size[-1]}",
                   f"- Every word kept exactly once: **{'yes' if complete else 'NO'}**",
                   f"- Clauses containing a table (check by eye): {sum(c['kind'] == 'table' for c in clauses)}",
                   f"- Pages where a second program read different letters or numbers: {len(differ)}"]
        report += [f"  - p{p}: {gap}" for p, gap in differ]
        report += ["- Clauses with text past the page edge, which the PDF does not show (confirm with the Registry): "
                   + (", ".join(f"{c['section']} (p{c['page_start']})" for c in clauses if c["off_page"]) or "none")]
        report += ["- Numbering slips in the document itself:"] + [f"  - {n}" for n in notes or ["none"]] + [""]
    ids = Counter(r["id"] for r in records)
    ok &= max(ids.values()) == 1
    (out_dir / "clauses.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                                           encoding="utf-8", newline="\n")
    (out_dir / "check.md").write_text("\n".join(report), encoding="utf-8", newline="\n")
    print("\n".join(report))
    sys.exit(0 if ok else "FAILED: words were lost or repeated, or two clauses share a label")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
