"""Have an AI compare every clause of the new documents with the printed page, with planted mistakes, and record what it passed.

    .venv\\Scripts\\python.exe src\\check_split.py policy-ai            # writes check/<document>/sheet.json, and the key to .tmp/
    .venv\\Scripts\\python.exe src\\check_split.py policy-ai --round 2  # a new sheet with other mistakes, after a checker failed
    .venv\\Scripts\\python.exe src\\check_split.py policy-ip --also policy-ai    # and the clauses of policy-ai that no check has passed yet
    .venv\\Scripts\\python.exe src\\check_split.py policy-ai --few      # only what has not passed yet, among 35 that have
    .venv\\Scripts\\python.exe src\\check_split.py policy-ai --mark     # reads check/<document>/problems.json

problems.json: {number: {"what": "text", "label", "title", "page", "lead_in" or "other", "printed": the words on the page, "note": ...}} for the items that
are wrong. The checker is not told that some were planted. It has to catch 95% of them (docs/PLAN.md), or nothing is recorded. The
clauses it found no fault with get "checked_by_ai" the next time src/more_clauses.py and src/scan_clauses.py run. The rest are listed.
"""
import json
import random
import re
import sys

from check_questions import ROOT
from more_clauses import OUT, fingerprint
from scan_judge import PASS, wrong_choices
from search import can_be_shown

CHECK = ROOT / "data" / "processed" / "check"


def spoil(record, what, rng, others):
    """A copy with one mistake in it and what was there, or None if this record has nowhere to put one."""
    if what == "text":
        spots = [(m, w) for m in re.finditer(r"\S+", record["text"]) if (w := wrong_choices(m[0], rng))]
        if not spots:
            return None
        spots = [s for s in spots if re.search(r"\d", s[0][0]) and s[0].start() > 0] or spots       # a wrong number does the most harm
        m, wrong = rng.choice(spots)
        return {**record, "text": record["text"][:m.start()] + wrong[0] + record["text"][m.end():]}, m[0]
    if what == "missing":                                        # a line from the middle is gone
        lines = record["text"].split("\n")
        if len(lines) < 4:
            return None
        n = rng.randrange(1, len(lines) - 1)
        return {**record, "text": "\n".join(lines[:n] + lines[n + 1:])}, lines[n]
    if what == "merged":                                         # the next rule has run into this one
        after = others[(others.index(record) + 1) % len(others)]
        return {**record, "text": record["text"] + "\n" + after["text"]}, record["text"]
    if what == "lead_in":
        wrong = [o["lead_in"] for o in others if o["lead_in"] and o["lead_in"][:40] != record["lead_in"][:40]]
        return ({**record, "lead_in": rng.choice(wrong)}, record["lead_in"]) if record["lead_in"] and wrong else None
    if what == "page":
        return {**record, "page_start": record["page_start"] + 2, "page_end": record["page_end"] + 2}, str(record["page_start"])
    digits = list(re.finditer(r"\d+", record["section"]))
    if not digits:
        return None
    m = digits[-1]
    return {**record, "section": record["section"][:m.start()] + str(int(m[0]) + 1) + record["section"][m.end():]}, record["section"]


KINDS = ["text"] * 8 + ["missing"] * 3 + ["merged"] * 2 + ["lead_in"] * 3 + ["label"] * 2 + ["page"] * 2
ANSWERS = {"missing": ("text", "other"), "merged": ("text", "other", "label", "page")}        # what a checker may fairly call it


def build(shown, seed=3407):
    """Return (items for the checker, {number: {"fingerprint" or "planted" and "printed"}})."""
    rng = random.Random(seed)
    order, planted = list(range(len(shown))), {}
    rng.shuffle(order)
    wanted = list(KINDS)
    order.sort(key=lambda i: not shown[i].get("checked_by_ai"))        # plant in clauses that already passed, as a planted one is not passed
    for i in order:
        for what in dict.fromkeys(wanted):
            if spoiled := spoil(shown[i], what, rng, shown):
                planted[i] = (what, *spoiled)
                wanted.remove(what)
                break
    items, key = [], {}
    for i, record in enumerate(shown):
        number = str(i + 1)
        key[number] = {"fingerprint": fingerprint(record), "id": record["id"]}
        if i in planted:
            what, record, printed = planted[i]
            key[number].update(planted=what, printed=printed)
        pages = [record["page_start"], record["page_end"]]
        items.append({"number": number, "document": record["id"].split(":")[0], "label": record["section"], "title": " / ".join(t for t in (record.get("chapter_title"), record.get("section_title")) if t),
                      "pdf_pages": pages, **({"printed_page": record["printed_page"]} if "printed_page" in record else {}), "lead_in": record["lead_in"], "text": record["text"]})
    return items, key


def mark(key, problems):
    """Return (planted caught, planted, fingerprints passed, {number: real problems}). A planted item is not passed: the checker gives one
    fault to an item, so a second one in it could go unsaid. It goes on the next sheet."""
    planted = [k for k, v in key.items() if "planted" in v]
    caught = [k for k in planted if k in problems and problems[k]["what"] in ANSWERS.get(key[k]["planted"], (key[k]["planted"],))]
    passed = [v["fingerprint"] for k, v in key.items() if k not in problems and "planted" not in v]
    return caught, planted, passed, {k: {"id": key[k]["id"], **p} for k, p in problems.items() if k not in caught}


def to_show(doc):
    return [r for r in map(json.loads, (OUT / f"{doc}.jsonl").read_text(encoding="utf-8").splitlines()) if can_be_shown(r)]


def main():
    doc = sys.argv[1]
    folder, secret = CHECK / doc, ROOT / ".tmp" / f"split_key_{doc}.json"
    if "--mark" in sys.argv:
        key, problems = (json.loads(p.read_text(encoding="utf-8")) for p in (secret, folder / "problems.json"))
        caught, planted, passed, real = mark(key, problems)
        print(f"{doc}: caught {len(caught)} of {len(planted)} planted mistakes; missed {[(k, key[k]['planted'], key[k]['printed']) for k in planted if k not in caught]}")
        for p in real.values():
            print(" ", p["id"], p["what"], "| printed:", repr(p.get("printed", ""))[:90], "|", p.get("note", "")[:160])
        if len(caught) < PASS * len(planted):
            sys.exit("The checker failed, so nothing is recorded.")
        path = OUT / "ai_checks.json"
        before = set(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else set()
        path.write_text(json.dumps(sorted((before | set(passed)) - {key[k]["fingerprint"] for k in real}), indent=0), encoding="utf-8")
        print(f"{len(passed)} clauses passed, {len(real)} to look at")
        return
    shown = to_show(doc)
    for other in sys.argv[sys.argv.index("--also") + 1:] if "--also" in sys.argv else []:
        shown += [r for r in to_show(other) if not r["checked_by_ai"]]
    if "--few" in sys.argv:             # a short sheet: what has not passed yet, among enough others to hide the planted mistakes in
        passed = [r for r in shown if r["checked_by_ai"]]
        few = random.Random(len(shown)).sample(passed, min(35, len(passed)))
        shown = [r for r in shown if not r["checked_by_ai"] or r in few]
    turn = int(sys.argv[sys.argv.index("--round") + 1]) if "--round" in sys.argv else 1
    items, key = build(shown, 3406 + turn)
    (folder / "problems.json").unlink(missing_ok=True)         # an earlier checker's answers do not fit the new sheet
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "sheet.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    secret.write_text(json.dumps(key, ensure_ascii=False), encoding="utf-8")
    print(f"{doc}: {len(items)} clauses to check")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
