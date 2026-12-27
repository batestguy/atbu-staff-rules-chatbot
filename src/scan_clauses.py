"""Split the four scanned documents into clauses, from the text that two readings and a judge agreed on.

    .venv\\Scripts\\python.exe src\\scan_clauses.py             # the documents that have been judged
    .venv\\Scripts\\python.exe src\\scan_clauses.py --draft     # also try the ones not judged yet; writes nothing

Reads scans_second/<document>/final/pNN.txt (src/compare_readings.py --apply). Writes more/<document>.jsonl and more/check_scans.md, on this
laptop only. A clause with a word that is still in doubt (⟦so⟧) gets "doubtful": true and is never shown to anyone.
Words cut at the end of a line are put together again. Nothing else in the wording changes, slips of the printer included.
page_start is the page of the PDF. The ICT policy was scanned as a booklet, two printed pages to a sheet and not in reading order, so its
clauses also carry printed_page.
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

from clauses import ROOT, Row, tokens
from compare_readings import SECOND
from more_clauses import OUT, add_lead_ins, cut_again, records, split

HYPHEN = re.compile(r"([A-Za-z]+)-$")
TITLE = re.compile(r"^(\d{1,2})\. ([A-Z].*(?:[^.]|etc\.))$")        # in the Act; its contents lists end every title with a full stop
NUMBERED = re.compile(r"^\d{1,2}\.\d{1,2}(\.\d{1,2})*\.?\s")
# Running heads and feet, by document
EDGE = {"laws-establishment": r"CAP\. A1|Abubakar Tafawa Balewa University, Bauchi Act|\[Issue 1\]|A1 . \d+",
        "policy-research-ethics": r"ATBU Research Ethics Policy and Procedures|\d{2}|[ivx]+",
        "policy-ip": r"Abubakar Tafawa Balewa University Intellectual Property Policy|\d{1,2}|[ivx]+",
        "policy-ict": r"ATBU ICT POLICY|pg\. ?\d+"}


def act():
    """'4. Kites' in the body, then schedules that count from 1 again. The body prints 24 to 26 twice; its own contents list and its
    cross-references call the second set 27 to 29, so those are the labels, with the printed number beside them."""
    now = {"part": None, "n": 0, "shift": 0, "terms": ""}

    def heading(row):
        if now["part"] is None:
            if row.text.startswith("An Act to "):
                now["part"] = ""
            return None
        m = re.match(r"^(FIRST|SECOND|THIRD) SCHEDULE$", row.text)
        if m:
            now.update(part=m[1].title() + " Schedule ", n=0, shift=0, terms="")
            return (now["part"].strip(), "")
        if re.match(r"^CHAPTER [A-Z]\d+$", row.text):
            return ("Subsidiary legislation", "")
        m = TITLE.match(row.text)
        if m:
            if not now["part"] and now["n"] == 26 and m[1] == "24":
                now["shift"] = 3
            n = int(m[1]) + now["shift"]
            if n == now["n"] + 1:
                label = f"{now['part']}{n}" + (f" (printed as {m[1]})" if now["shift"] else "")
                now.update(n=n, terms=label if m[2] == "Interpretation" and not now["part"] else "")
                return (label, m[2])
        if now["terms"]:
            m = re.match(r"^“([^”]+)” ", row.text)
            if m:
                return (f"{now['terms']}, {m[1]}", "Interpretation")
            if row.text.startswith("(2) "):
                return (f"{now['terms']}(2)", "Interpretation")
        return None
    return heading


def follows(new, last):
    """Is 4.2.1 or 4.3 or 5.1 the next number after 4.2? One number may be missing, as printed documents do skip."""
    if len(new) > len(last):
        return new[:-1] == last and new[-1] == 1
    return new[:-1] == last[:len(new) - 1] and 0 < new[-1] - last[len(new) - 1] <= 2


def ethics():
    """'2.0 Kites', '2.1 Large Kites'. Section 1.4 has a paragraph to each subject: 'Ropes: ...'."""
    last, body = [(0, 0)], [False]

    def heading(row):
        if row.page < 6:
            return None
        if row.text == "Acknowledgements":
            return ("Acknowledgements", "")
        m = re.match(r"^(\d)\.(\d{1,2})\s+([A-Z].*)", row.text)
        if m:
            new = (int(m[1]), int(m[2]))
            if new == (last[0][0] + 1, 0) or follows(new, last[0]):
                last[0], body[0] = new, True
                return (f"{m[1]}.{m[2]}", m[3])
        m = last[0] == (1, 4) and (row.gap or body[0]) and re.match(r"^([A-Z][A-Za-z ]{2,50}):\s", row.text)
        body[0] = False
        return (f"1.4 ({m[1]})", "Research Ethical Policy Issues: " + m[1]) if m else None
    return heading


def property_policy():
    """'4.0 KITES', then numbered rules 4.1, 4.1.1 and 4.1.1.1. The one-word lists in 3.0 and 7.8 stay whole."""
    last, title = [(0,)], [""]

    def heading(row):
        if row.page < 10:
            return None
        if row.text == "Acknowledgements":
            return ("Acknowledgements", "")
        m = re.match(r"^(\d{1,2}(?:\.\d{1,2}){1,3})\.?\s+(\S.*)", row.text)
        if not m:
            return None
        new = tuple(int(n) for n in m[1].split("."))
        if len(new) == 2 and new[1] == 0 and new[0] == last[0][0] + 1:
            last[0], title[0] = (new[0],), m[2]
            return (f"{new[0]}.0", m[2])
        if new[0] == 3 or new[:2] == (7, 8) and len(new) == 3 or not follows(new, last[0]):
            return None
        last[0] = new
        return (m[1], title[0])
    return heading


def ict():
    """'2.1.1 Kites' under SECTION TWO; before them, one definition to a term."""
    last = [(0,)]

    def heading(row):
        if row.page < 10:
            return None
        if row.text in ("DEFINITION OF TERMS", "CONCLUSION"):
            return (row.text.capitalize(), "")
        if row.gap and row.text.startswith("Certainly, "):        # a drafting note that was left in the printed policy
            return ("Drafting note", "")
        if row.text.startswith("SECTION ") and row.text.isupper():
            last[0] = (last[0][0] + 1,)
            return (f"{last[0][0]}", row.text)
        if row.page < 13:
            return (f"Definitions ({row.text})", "Definition of terms") if row.gap and len(row.text) < 60 and row.text[-1] not in ".,:;" else None
        m = re.match(r"^(\d(?:\.\d){1,3})\s+([A-Z].*)", row.text)
        if m:
            new = tuple(int(n) for n in m[1].split("."))
            if not follows(new, last[0]):
                raise ValueError(f"printed page {row.page}: {m[1]} follows {last[0]}")
            last[0] = new
            return (m[1], m[2])
        return None
    return heading


HEADINGS = {"laws-establishment": act, "policy-research-ethics": ethics, "policy-ip": property_policy, "policy-ict": ict}
FRONT = {"First Schedule", "Second Schedule", "Third Schedule", "Subsidiary legislation", "Acknowledgements", "Definition of terms", "Conclusion", "Drafting note"}
# A definition that the policy's own editor marked for deletion; the note was printed with it
SET_ASIDE = {"policy-ip": {"4.3"}}


def booklet_order(texts):
    """{half sheet: printed page}. Side n of a booklet holds page n - 1 and the page as far from the other end, the lower one on the left when
    n is odd; the cover is a sheet of its own with the front on the right. Every page number that is printed has to agree, so the sheets that have none (covers and section names) can be trusted."""
    total, out = 2 * max(int(p[1:3]) for p in texts) - 1, {}
    for p, text in texts.items():
        low = int(p[1:3]) - 1
        out[p] = low if (low % 2 == 0 and low > 0) == p.endswith("a") else total - low
        printed = re.search(r"^pg\. ?(\d+)$", text, re.M)
        if printed and int(printed[1]) != out[p]:
            raise ValueError(f"{p} is printed as page {printed[1]} but should be {out[p]}")
    return out


def join_titles(rows):
    """Put a heading that runs over two lines on one line."""
    out, i = [], 0
    while i < len(rows):
        row = rows[i]
        i += 1
        while i < len(rows) and NUMBERED.match(row.text) and not NUMBERED.match(rows[i].text) and not rows[i].gap:
            both = f"{row.text} {rows[i].text}"
            capitals = both.upper() == both
            alone = (i + 1 == len(rows) or NUMBERED.match(rows[i + 1].text)) and not re.search(r"[.;:,]$", both)
            cut = re.search(r"\b(and|Sub-)$", row.text) and len(both) < 110 and re.match(r"^\d\.\d+ ", row.text) and rows[i].text[-1] != "."
            if not (capitals or alone or cut):
                break
            row.text = both.replace("- ", "-")
            i += 1
        out.append(row)
    return out


def whole_words(rows, known):
    """Put words cut at the end of a line together: 'har-/bour' is harbour, 'Vice-/Captain' keeps its hyphen."""
    hyphened = {w.lower() for r in rows for w in re.findall(r"[A-Za-z]+-[A-Za-z]+", r.text)}
    out = []
    for row in rows:
        m = out and HYPHEN.search(out[-1].text)
        n = m and re.match(r"^([A-Za-z]+)(\S*)\s*", row.text)
        if n:
            a, b = m[1].lower(), n[1].lower()
            keep = f"{a}-{b}" in hyphened or (a + b not in known and a in known and b in known)
            out[-1].text = out[-1].text[:-1] + ("-" if keep else "") + n[1] + n[2]
            row.text = row.text[n.end():]
            if not row.text:
                continue
        out.append(row)
    return out


def rows_of(doc, texts, known):
    """(rows in reading order, lines that belong to no clause, {printed page: PDF page} for the booklet)."""
    pages = booklet_order(texts) if doc == "policy-ict" else {p: int(p[1:]) for p in texts}
    edge, rows, structure = re.compile(rf"(?:{EDGE[doc]})"), [], []
    for p in sorted(texts, key=lambda p: pages.get(p, 0)):
        lines, blank = [l.rstrip() for l in texts[p].splitlines()], True
        filled = [i for i, l in enumerate(lines) if l.strip()]
        ends = set(filled[:2] + filled[-2:])
        for i, line in enumerate(lines):
            if not line.strip():
                blank = True
                continue
            row = Row(pages.get(p, 0), 0, line.strip(), False, float(blank), line.count(" | "))
            if i in ends and edge.fullmatch(re.sub(r"[⟦⟧]", "", row.text)):
                structure.append(row)
                continue
            blank = False
            rows.append(row)
    if doc == "laws-establishment":        # a line that names a group of sections stands alone before the first of them
        for i in range(len(rows) - 1, 0, -1):
            if rows[i].page > 1 and (TITLE.match(rows[i].text) or rows[i].text == "FIRST SCHEDULE") and re.match(r"^[A-Z][A-Za-z ,.]+[A-Za-z]$", rows[i - 1].text) \
                    and rows[i - 1].gap and rows[i].gap and (rows[i - 1].page < 17 or rows[i].text == "FIRST SCHEDULE"):
                structure.append(rows.pop(i - 1))
    return whole_words(join_titles(rows), known), structure, {n: int(p[1:3]) for p, n in pages.items()} if doc == "policy-ict" else {}


def finish(doc, clauses, sheets):
    """Chapter names, the words an item depends on, kinds, doubtful words and page numbers."""
    add_lead_ins(clauses)
    by = {c["section"]: c for c in clauses}
    names = {}
    for c in clauses:                      # what a chapter or schedule is about
        lines = [l for l in c["text"].split("\n") if not re.match(r"^(\[.*|\w+ SCHEDULE|SECTION \w+)$", l)]
        if re.fullmatch(r"\d+(\.0)?|\w+ Schedule", c["section"]) and lines and (doc != "laws-establishment" or c["section"].endswith(" Schedule")):
            names[c["section"].removesuffix(".0")] = re.sub(r"^\d+\.0+ ", "", lines[0])
    for c in clauses:
        label, lines = c["section"], c["text"].split("\n")
        top = re.match(r"^(\w+ Schedule|\d+)", label)
        c["chapter"] = top[1] if top else label.split(" ")[0]
        c["chapter_title"] = names.get(c["chapter"], "")
        if len(c["section_title"]) > 80 and not c["section_title"].isupper():       # the first line of a rule that has no title
            c["section_title"] = ""
        numbered = re.fullmatch(r"(\w+ Schedule )?\d+(\.\d+)*( \(printed as \d+\))?", label)
        if c["chapter_title"] == c["section_title"]:
            c["chapter_title"] = ""            # said once is enough, or the search counts its words twice
        if re.sub(r" p\d+$", "", label) in FRONT or label == "front":
            c["kind"] = "front"
        elif numbered and (len(lines) == 1 and lines[0][-1] not in ".;:" or label + ".1" in by and len(c["text"]) < 120
                           or re.fullmatch(r"\d", label) and len(c["text"]) < 120):
            c["kind"] = "heading"
    for c in clauses:
        label = c["section"]
        parent = by.get(label.rsplit(".", 1)[0]) if re.match(r"^\d+(\.\d+){2,}", label) else by.get(label.split(",")[0]) if ", " in label else None
        if parent and len(parent["text"]) < 400:
            c["lead_in"] = "\n".join(t for t in (parent["text"], c["lead_in"]) if t)
        c["doubtful"] = "⟦" in c["text"] + c["lead_in"] or label in SET_ASIDE.get(doc, ())
        if sheets:
            c["printed_page"] = c["page_start"]
            c["page_start"], c["page_end"] = sheets[c["page_start"]], sheets[c["page_end"]]
    for c in clauses:                      # a text that only brings in the items after it: they all carry it, so it is not shown alone
        if c["kind"] == "clause" and c["text"][-1] in ":—" and any(d["lead_in"].endswith(c["text"][-60:]) for d in clauses):
            c["kind"] = "heading"


def passed_over(clauses):
    """Lines that begin like a numbered heading but were left inside a clause, for a person or an AI to look at."""
    return [f"{c['section']}: {line[:40]}" for c in clauses if c["kind"] != "front" for line in c["text"].split("\n")[1:]
            if re.match(r"^\d{1,2}(\.\d{1,2})*\.?\s+[A-Z]", line)]


def plain(text):
    return Counter(ch for ch in text.lower() if ch.isalnum())


def main():
    draft = "--draft" in sys.argv
    with open(ROOT / "data" / "manifest.csv", encoding="utf-8") as f:
        documents = {d["doc_id"]: d for d in csv.DictReader(f)}
    known = {w for path in [ROOT / "data/processed/clauses.jsonl", OUT / "policy-ai.jsonl", OUT / "guidelines-pg-2025.jsonl"]
             for line in Path(path).read_text(encoding="utf-8").splitlines() for w in re.findall(r"[a-z]+", json.loads(line)["text"].lower())}
    report, ok = ["# Checks on the scanned documents", "", "Made by `src/scan_clauses.py`. Stays on this laptop.", ""], True
    for doc, make in HEADINGS.items():
        folder = SECOND / doc / "final"
        judged = folder.exists()
        if not judged and not draft:
            report += [f"## {doc}", "", "- Not judged yet", ""]
            continue
        texts = {p.stem: p.read_text(encoding="utf-8") for p in sorted((folder if judged else SECOND / doc).glob("p*.txt"))}
        words = known | {w for t in texts.values() for l in t.splitlines() for w in re.findall(r"[a-z]+", re.sub(r"[A-Za-z]+-$|^\s*[A-Za-z]+", "", l).lower())}
        rows, structure, sheets = rows_of(doc, texts, words)
        clauses, extra = split(rows, make())
        clauses = cut_again(doc, clauses)
        finish(doc, clauses, sheets)
        used = Counter(t for c in clauses for t in tokens(c["text"])) == Counter(t for r in rows for t in tokens(r.text)) and not extra
        whole = used and plain("".join(texts.values())) == plain("".join(r.text for r in rows + structure))
        out = records(documents[doc], clauses)
        again = [i for i, n in Counter(r["id"] for r in out).items() if n > 1]
        ok &= whole and not again
        if not draft:
            (OUT / f"{doc}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8", newline="\n")
        size = sorted(len(c["text"]) for c in clauses)
        report += [f"## {doc}" + ("" if judged else " (draft: not judged)"), "",
                   f"- Clauses: {len(out)} {dict(Counter(c['kind'] for c in clauses))}; median {size[len(size) // 2]} characters, longest {size[-1]}",
                   f"- Every word kept exactly once, and every letter of the judged pages: **{'yes' if whole else 'NO'}**",
                   f"- Set aside as doubtful: {[c['section'] for c in clauses if c['doubtful'] and c['kind'] != 'front']}", f"- Numbered lines left inside a clause: {passed_over(clauses)}", *([f"- SAME LABEL TWICE: {again}"] if again else []), ""]
    if not draft:
        (OUT / "check_scans.md").write_text("\n".join(report), encoding="utf-8", newline="\n")
    print("\n".join(report))
    sys.exit(0 if ok else "FAILED: words were lost or repeated, or two clauses share a label")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
