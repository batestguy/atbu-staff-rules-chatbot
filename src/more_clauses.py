"""Split the other ATBU documents into clauses, losing and changing nothing. The staff rules stay with src/clauses.py.

    .venv\\Scripts\\python.exe src\\more_clauses.py

Writes data/processed/more/<document>.jsonl and more/check.md, on this laptop only. It never touches clauses.jsonl, so the owner's
checks on the staff rules are safe. Each document has its own headings, given in HEADINGS. Kinds that are never shown to anyone:
heading, front (title page, contents, thanks) and sample (made-up examples of how a thesis page should look).
"""
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import replace

import pymupdf

from clauses import MAX_LEAD_IN, NUMBER, PLAIN, ROOT, kind_of, letters, poppler_pages, read_rows, split_long, text_of, tokens

OUT = ROOT / "data" / "processed" / "more"
# Shown on every card for the document, with "not confirmed as in force"
LABELS = {"guidelines-pg-2025": "mainly about students", "policy-ai": "Senate approval not shown", "policy-ip": "date of Senate approval left blank",
          "policy-ict": "printed period has ended", "laws-establishment": "later amendments not checked"}


def ai_policy():
    """'5. Kites' and '5.1 Large Kites', bold at the margin; before them, one definition to a bold term."""
    last = [0]

    def heading(row):
        m = row.bold and re.match(r"^(\d{1,2})(?:\.(\d))?\.?\s+([A-Z].*)", row.text)
        if m and int(m[1]) in (last[0], last[0] + 1) and (m[2] or int(m[1]) > last[0]):
            last[0] = int(m[1])
            return (m[1] + (f".{m[2]}" if m[2] else ""), m[3])
        m = row.bold and re.match(r"^(Appendix [A-Z]|Bibliography)\b:?\s*(.*)", row.text)
        if m:
            return (m[1], m[2] or m[1])
        m = row.bold and row.page > 1 and not last[0] and re.match(r"^([^:]{2,60}):\s", row.text)
        return (f"Definitions ({m[1]})", "Acronyms and Definitions") if m else None
    return heading


def pg_regulations():
    """'17. Kites', bold at the margin, numbered 1 then 10 to 69; section 1 has parts (a) to (h), section 60 parts (a) to (n) and 1.1 to 1.6."""
    now = {"n": 0, "part": "", "style": False}

    def heading(row):
        plain_part = now["n"] == 60 and not now["style"] and re.match(r"^l\.\s+Chapter\b", row.text)      # the one part not in bold
        style_part = now["n"] == 61 and row.x < 120 and re.match(r"^([a-z])\.?\s+([A-Z].*)", row.text)      # 'f Kites', often not in bold
        if style_part and ord(style_part[1]) == ord(now["part"] or "`") + 1:
            now["part"] = style_part[1]
            return (f"61({style_part[1]})", style_part[2])
        if not row.bold and not plain_part or row.page < 6:
            return None
        if now["part"] == "h" and now["n"] == 1 and row.text == "NB":       # stands after the last programme but is about all of them
            return ("1(h) NB", "Admission Requirements")
        if now["n"] == 69 and row.text.startswith("CERTIFICATION OF AWARD"):
            return ("Award form", "Certification of award form")
        m = re.match(r"^(\d{1,2})(?:\.(\d))?\.?\s+(\S.*)", row.text)
        if m and row.x < 150:
            n = int(m[1])
            if n == now["n"] + 1 or (n == now["n"] and m[2]) or (now["n"] == 1 and n == 10):
                now.update(n=n, part="", style=False)
                return (m[1] + (f".{m[2]}" if m[2] else ""), m[3])
            if now["n"] == 60 and n == 1 and m[2] and m[2] != "0":
                now["style"] = True
                return (f"60 ({m[1]}.{m[2]})", m[3])
        m = re.match(r"^([a-z])\.\s+(\S.*)", row.text)
        if m and now["n"] == 1:
            if row.x > 170 and m[1] <= "h":
                now["part"] = m[1]
                return (f"1({m[1]})", m[2])
            if now["part"] == "h" and row.x < 120:
                return (f"1(h)({m[1]})", "Admission Requirements: " + m[2])
        if m and now["n"] == 60 and not now["style"] and m[1] > (now["part"] or "`"):
            if ord(m[1]) != ord(now["part"] or "`") + 1:
                raise ValueError(f"p{row.page}: part ({m[1]}) follows ({now['part']}), so a part was missed")
            now["part"] = m[1]
            return (f"60({m[1]})", m[2])
        return None
    return heading


FOOTER = {"policy-ai": re.compile(r"^Page \d+ of 15$"), "guidelines-pg-2025": re.compile(r"^(\d{1,2}|[ivx]{1,4})$")}
HEADINGS = {"policy-ai": ai_policy, "guidelines-pg-2025": pg_regulations}
SAMPLES = {"guidelines-pg-2025": {"60(c) p51", "60(i)", "66", "60 (1.3)(a) p62", "Award form", *(f"58({n})" for n in range(1, 21))}}
FRONT = {"policy-ai": {"Bibliography"}}
# (h) ends in its own list i) to vi), and "i)" also looks like the letter after h. The label a reader would look for is (h).
RELABEL = {"guidelines-pg-2025": {"24(i)": ("24(h) i) onwards", "24(h)")}}


# An item whose first words lean on the items before it ('However, an extension ...'): it is given their text
NEEDS = {"guidelines-pg-2025": {"17(c)": ["17(b)"], "17(p)": ["17(l)", "17(n)"], **{f"1(h)({p})": ["1(h)"] for p in "abcd"}}}
# Items whose printed numbers jump or run backwards, so that the general method left several of them in one clause
CUT_AGAIN = {"guidelines-pg-2025": {"61(g)(ii)"}, "policy-research-ethics": {"3.2(xi)", "3.2(xviii)", "3.2(xxi)"}}


# 'harbour. c. Kites': the last word of one item and the start of the next, printed on one line
MID_LINE = {"guidelines-pg-2025": re.compile(r"^([A-Za-z]+\.) ([a-z]\. [A-Z].*)$")}


# Sections whose printed title runs on to a second line, and what stands there
TITLE_GOES_ON = {"guidelines-pg-2025": {"55": "Programmes", "59": "Programmes"}}


def finish_titles(doc, clauses):
    for c in clauses:
        more = TITLE_GOES_ON.get(doc, {}).get(re.match(r"\w*", c["section"])[0])
        for field in ("chapter_title", "section_title"):
            if more and c[field] and not c[field].endswith(more):
                c[field] += " " + more


# Tables whose cells run over several lines, so that reading straight across mixes them: the page, where the second and third columns
# begin, how far down the title goes and the whole table, and what starts a new row in the first column
COLUMNS = {"policy-ai": {"Appendix A": (14, 700, (190, 325), 120, "Phase")}}


def by_columns(words, starts, title_ends, new_row):
    """words: (x, y of the bottom, text). Return the lines above title_ends as they are, then one line for each row: 'cell | cell | cell'."""
    title, rows = defaultdict(list), []
    for x, y, word in sorted(words, key=lambda w: (round(w[1] / 3), w[0])):
        if y < title_ends:
            title[round(y / 3)].append((x, word))
    body = [w for w in words if w[1] >= title_ends]
    tops = sorted(y for x, y, word in body if x < starts[0] and word == new_row)
    for top, below in zip(tops, tops[1:] + [float("inf")]):
        cells = [[] for _ in range(len(starts) + 1)]
        for x, y, word in sorted((w for w in body if top - 3 <= w[1] < below - 3), key=lambda w: (w[1], w[0])):
            cells[sum(x >= s for s in starts)].append(word)
        rows.append(" | ".join(" ".join(c) for c in cells))
    return "\n".join([" ".join(word for _, word in line) for _, line in sorted(title.items())] + rows)


def put_in_columns(doc, pdf, clauses):
    for section, (page, bottom, *how) in COLUMNS.get(doc, {}).items():
        clause = next(c for c in clauses if c["section"] == section)
        text = by_columns([(w[0], w[3], w[4]) for w in pymupdf.open(pdf)[page - 1].get_text("words") if w[3] < bottom], *how)
        if Counter(tokens(text.replace("|", " "))) != Counter(tokens(clause["text"])):
            raise ValueError(f"{section}: the table in columns does not hold the same words")
        clause["text"] = text


def cut_lines(doc, rows):
    out = []
    for row in rows:
        m = doc in MID_LINE and MID_LINE[doc].match(row.text)
        out += [replace(row, text=m[1]), replace(row, text=m[2])] if m else [row]
    return out


def cut_again(doc, clauses):
    """Cut the clauses in CUT_AGAIN at every roman number that starts a line, or that stands in one with three letters or more.
    A number the document prints twice gets 'second'."""
    todo, out = set(CUT_AGAIN.get(doc, ())), []
    for c in clauses:
        if c["section"] not in todo:
            twice = todo != set(CUT_AGAIN.get(doc, ())) and any(o["section"] == c["section"] for o in out)
            out.append({**c, "section": c["section"] + " second"} if twice else c)
            continue
        todo.discard(c["section"])
        parent = c["section"].rsplit("(", 1)[0]
        for part in re.split(r"\n(?=\(?[ivx]+[.)]\s)| (?=[ivx]{3,}\.\s)", c["text"]):
            label = f"{parent}({re.match(r'^[(]?([ivx]+)', part)[1]})"
            label += " second" if any(o["section"] == label for o in out) else ""
            out.append({**c, "section": label, "text": part})
    if todo:
        raise ValueError(f"{sorted(todo)} no longer there: look at the split again")
    return out


def add_needed(doc, clauses):
    by = {c["section"]: c for c in clauses}
    for label, needed in NEEDS.get(doc, {}).items():
        by[label]["lead_in"] = "\n".join([by[label]["lead_in"], *(by[n]["text"] for n in needed)]).strip()


def split(rows, heading, footer=None):
    """Return (clauses, words that are not part of any clause)."""
    structure, sections = [], [("front", "", [])]
    last_of_page = {r.page: i for i, r in enumerate(rows)}
    for i, row in enumerate(rows):
        if footer and footer.match(row.text) and last_of_page[row.page] == i:
            structure.append(row)
            continue
        found = heading(row)
        if found:
            sections.append((*found, []))
        sections[-1][2].append(row)
    clauses, seen, titles = [], Counter(), {}
    for label, title, part in sections:
        if not part:
            continue
        titles[label] = title
        above = titles.get(re.sub(r"(\.\d|\([^()]*\))$", "", label).strip(), "") if label != "front" else ""
        for path, lead_in, piece in split_long(part, label):
            seen[path] += 1
            path += f" #{seen[path]}" if seen[path] > 1 else ""
            kind = "front" if label == "front" else "clause" if label.startswith("Definitions") else "heading" if len(piece) == 1 and piece[0] is part[0] and re.match(r"^\S+\s", piece[0].text) \
                and not piece[0].text.rstrip().endswith((".", ";", ":")) and label[0].isdigit() else kind_of(piece)
            clauses.append({"section": path, "chapter": re.match(r"^\w+", label)[0], "chapter_title": above if above != title else "",
                            "section_title": title, "lead_in": lead_in, "page_start": piece[0].page, "page_end": piece[-1].page,
                            "kind": kind, "off_page": any(r.off_page for r in piece), "text": text_of(piece)})
    return clauses, structure


def last_sentence(text):
    """The sentence that brings in the list, from a text too long to repeat whole with every item."""
    return re.split(r"(?<=[.;:])\s+(?=[A-Z])", text.strip())[-1]


def add_lead_ins(clauses):
    """clauses.split_long drops the text above an item when it is over MAX_LEAD_IN letters, and with it words such as
    'The following are not allowed:'. Give the item the last sentence of that text instead."""
    by = {re.sub(r" p\d+$", "", c["section"]): c for c in clauses}        # of a text cut at page ends, the last part stands next to the list
    for c in clauses:
        parent = by.get(re.sub(r"\([^()]*\)( p\d+)?$", "", c["section"]))
        if parent and parent is not c and parent["section_title"] == c["section_title"] and len(parent["text"]) > MAX_LEAD_IN and parent["section"][0].isdigit():
            brings_in = last_sentence(parent["text"])
            if brings_in.endswith((":", "—")) and brings_in not in c["lead_in"]:
                c["lead_in"] = "\n".join(t for t in (c["lead_in"], brings_in) if t)


def finish(clauses, samples=(), front=(), relabel=()):
    """Mark what is not a rule, and put right the few labels that the general method gets wrong."""
    add_lead_ins(clauses)
    by = {c["section"]: c for c in clauses}
    for label in set(samples) | set(relabel):
        if label not in by:
            raise ValueError(f"{label} is no longer a clause: look at the split again")
    for c in clauses:
        c["kind"] = "sample" if c["section"] in samples else "front" if c["section"].split("(")[0].split(" p")[0] in front else c["kind"]
        if c["section"] in relabel:
            c["section"], parent = relabel[c["section"]]
            c["lead_in"] = by[parent]["text"]


def compare(pdf, rows, clauses, structure):
    """Return (every word kept once?, [(page, how a second program's reading differs)])."""
    kept = Counter(t for c in clauses for t in tokens(c["text"])) + Counter(t for r in structure for t in tokens(r.text))
    whole, differ = Counter(t for r in rows for t in tokens(r.text)) == kept, []
    for n, other in enumerate(poppler_pages(pdf, max(r.page for r in rows)), 1):
        ours = "\n".join(r.text for r in rows if r.page == n)
        for what, read in (("numbers", lambda t: Counter(NUMBER.findall(t.translate(PLAIN)))), ("letters", letters)):
            a, b = read(ours), read(other)
            if a != b:
                differ.append((n, f"{what} only in ours: {' '.join(sorted((a - b).elements()))[:120] or 'none'}; "
                                  f"only in the other: {' '.join(sorted((b - a).elements()))[:120] or 'none'}"))
    return whole, differ


FIELDS = ("id", "kind", "chapter_title", "section_title", "lead_in", "text", "page_start", "page_end", "printed_page")


def fingerprint(record):
    """Changes when anything a reader sees changes, so an AI check holds only for the exact record that was checked."""
    return hashlib.sha256(json.dumps([record.get(k) for k in FIELDS], ensure_ascii=False).encode()).hexdigest()[:16]


def ai_checked():
    """What src/check_split.py recorded: the fingerprints of the records an AI compared with the page and found right."""
    path = OUT / "ai_checks.json"
    return set(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else set()


def records(doc, clauses):
    done = ai_checked()
    out = [{"id": f"{doc['doc_id']}:{c['section']}", "doc_id": doc["doc_id"], "version": doc["version"], "staff_group": doc["staff_group"],
            "in_force": doc["in_force"], "label": LABELS.get(doc["doc_id"], ""), **c, "checked_by_person": False, "checked_by_ai": False}
           for c in clauses]
    for r in out:
        r["checked_by_ai"] = fingerprint(r) in done
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "data" / "manifest.csv", encoding="utf-8") as f:
        documents = {d["doc_id"]: d for d in csv.DictReader(f)}
    report, ok = ["# Checks on the other documents", "", "Made by `src/more_clauses.py`. Stays on this laptop.", ""], True
    for doc_id, make in HEADINGS.items():
        pdf = ROOT / "data" / "raw" / f"{doc_id}.pdf"
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != documents[doc_id]["sha256"]:
            sys.exit(f"{pdf.name} does not match its checksum in data/manifest.csv")
        rows = cut_lines(doc_id, read_rows(pdf))
        clauses, structure = split(rows, make(), FOOTER.get(doc_id))
        clauses = cut_again(doc_id, clauses)
        finish(clauses, SAMPLES.get(doc_id, ()), FRONT.get(doc_id, ()), RELABEL.get(doc_id, {}))
        add_needed(doc_id, clauses)
        finish_titles(doc_id, clauses)
        whole, differ = compare(pdf, rows, clauses, structure)
        put_in_columns(doc_id, pdf, clauses)
        out = records(documents[doc_id], clauses)
        ids = Counter(r["id"] for r in out)
        ok &= whole and max(ids.values()) == 1
        (OUT / f"{doc_id}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8", newline="\n")
        size = sorted(len(c["text"]) for c in clauses)
        report += [f"## {doc_id}", "", f"- Clauses: {len(out)} {dict(Counter(c['kind'] for c in clauses))}; median {size[len(size) // 2]} characters, longest {size[-1]}",
                   f"- Every word kept exactly once: **{'yes' if whole else 'NO'}**",
                   f"- Pages where a second program read something else: {len({n for n, _ in differ})}"] + [f"  - p{n}: {d}" for n, d in differ] + [""]
    (OUT / "check.md").write_text("\n".join(report), encoding="utf-8", newline="\n")
    print("\n".join(report))
    sys.exit(0 if ok else "FAILED: words were lost or repeated, or two clauses share a label")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
