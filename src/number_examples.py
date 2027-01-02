"""New examples for what Reader still gets wrong: dates and sums, lines of a table, answers in two parts. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\number_examples.py free              how many rules may be used, and for what
    .venv\\Scripts\\python.exe src\\number_examples.py check first       look for mistakes in data/processed/train_numbers/first.jsonl
    .venv\\Scripts\\python.exe src\\number_examples.py page first        the owner's checking page for it, first.html beside it
    .venv\\Scripts\\python.exe src\\number_examples.py check questions    the 40 test questions: the other way round, on rules Reader never saw

One example per line, as for src/check_training.py, and "sort": sum, table or both. Why and how many: docs/PLAN.md, 2027-01-01.
They rest only on rules that no locked test and no practice question needs, nor a close relative of one: otherwise the practice score would show
what was taught, not what was learned.
"""
import json
import sys
from collections import Counter

from check_questions import ROOT, load, off_limits
from check_training import problems, rare, read_test, runs, too_close, usable

FOLDER = ROOT / "data" / "processed" / "train_numbers"
SORTS = {"sum": "Dates and sums", "table": "Lines of a table", "both": "Answers in two parts"}


def close_to(ids, pairs):
    """These rules and every close relative of one."""
    return set(ids) | {b for p in pairs for a, b in (p, p[::-1]) if a in ids}


def free_rules(clauses, pairs, held, practice):
    """Rules a new example may rest on."""
    shut = close_to({i for i in clauses if held(i)}, pairs) | close_to(practice, pairs)
    return {i for i, c in clauses.items() if i not in shut and usable(c, held)}


def unseen_rules(clauses, pairs, held, practice):
    """Rules Reader was never trained on, because a practice question needs them or a close relative. The 40 test questions rest on these.
    Neither a locked test's rules nor their relatives are among them."""
    tested = close_to({i for i in clauses if held(i)}, pairs)
    return {i for i in close_to(practice, pairs) if i not in tested and usable(clauses[i], held)}


def faults(records, free, asked):
    """What src/check_training.py does not look for. asked: (runs, uncommon words) of each practice question."""
    out = []
    for n, r in enumerate(records, 1):
        if r.get("sort") not in SORTS:
            out.append((n, f"sort must be one of {sorted(SORTS)}"))
        if shut := [i for i in r["clauses"] if i not in free]:
            out.append((n, f"rule not for this set: {shut}"))
        if any(too_close(q, asked) for q in r["questions"]):
            out.append((n, "too close to a practice question"))
    return out


def material():
    from reader_sets import ALL, read
    from tune_search import relatives
    clauses, (tests, held) = load("second")[1], off_limits()
    practice = read(ALL.format("practice"))
    free = free_rules(clauses, relatives(list(clauses.values())), held, {i for r in practice for i in r["needed"]})
    unseen = unseen_rules(clauses, relatives(list(clauses.values())), held, {i for r in practice for i in r["needed"]})
    return clauses, tests, held, practice, free, unseen


def main(step, name=None):
    clauses, tests, held, practice, free, unseen = material()
    if step == "free":
        print(len(free), "of", len(clauses), "rules may be used:", dict(Counter(clauses[i]["doc_id"] for i in free)))
        print(len(unseen), "more only for the 40 test questions")
        return
    records = [json.loads(line) for line in (FOLDER / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()]
    asked = [(runs(q), rare(q)) for r in practice for q in r["questions"]]
    found = sorted(problems(records, clauses, held, read_test(tests)) + faults(records, unseen if name == "questions" else free, asked))
    print(len(records), "examples:", dict(Counter(r["sort"] for r in records)), "|", len(found), "problems")
    for n, what in found:
        print(f"  line {n}: {what}")
    if found:
        sys.exit(1)
    if step == "page":
        import question_page
        question_page.TITLES = SORTS
        rows = [{**r, "id": f"new-{n:03d}", "type": r["sort"], "checked_by_owner": False, "searched": []} for n, r in enumerate(records, 1)]
        text = question_page.build(rows, clauses).replace("Check the test questions", "Check the new examples").replace("question_checks.json", f"{name}_checks.json")
        (FOLDER / f"{name}.html").write_text(text, encoding="utf-8", newline="\n")
        print(FOLDER / f"{name}.html")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] != ["free"] and not (len(sys.argv) == 3 and sys.argv[1] in ("check", "page")):
        sys.exit(__doc__)
    main(*sys.argv[1:])
