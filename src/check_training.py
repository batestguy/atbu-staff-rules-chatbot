"""Check drafted training examples against the clauses of all eight documents and the locked tests.

    .venv\\Scripts\\python.exe src\\check_training.py data\\processed\\train_draft\\a.jsonl [more files]

Says which line has which problem. It never prints a test question, only that a line is too close to one.
One JSON object per line: kind, staff_group, clauses, questions, answers, worked_out (numbers the writer calculated).
staff_group is senior, junior or both for the staff rules, all for the other documents. An example that compares the two keeps the staff group.
"""
import json
import sys
from collections import Counter

from check_questions import COPIED, load, numbers, off_limits, words

KINDS = {"fact", "situation", "compare", "clarify", "follow_up", "not_covered"}
COMMON = set("a an and are as at be by can do does for from get have how i if in is it many me much my of on or our the they to "
             "up we what when who will with you your staff university rules rule".split())
RUN = 6             # this many words in a row shared with a test question is too close
OVERLAP = 0.7       # or this share of the uncommon words


def runs(text, n=RUN):
    w = words(text)
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def rare(text):
    return set(words(text)) - COMMON


def too_close(question, test):
    """test is a list of (runs, uncommon words) for each test question."""
    r, u = runs(question), rare(question)
    return any(r & tr or (len(u) > 2 and len(tu) > 2 and len(u & tu) / len(u | tu) >= OVERLAP) for tr, tu in test)


def usable(clause, held_out):
    salary = clause["section"].split(".")[0] == "App" and clause["chapter"] in ("App. I", "App. IA", "App. IB")
    return clause["kind"] != "heading" and not clause["off_page"] and not held_out(clause["id"]) and not salary


def problems(records, clauses, held_out, test):
    found, seen = [], set()
    for n, r in enumerate(records, 1):
        def bad(what):
            found.append((n, what))
        lacking = {"kind", "staff_group", "clauses", "questions", "answers"} - set(r)
        if lacking or r["kind"] not in KINDS:
            bad(f"kind must be one of {sorted(KINDS)}; missing {sorted(lacking)}")
            continue
        if not r["questions"] or len(r["questions"]) != len(r["answers"]):
            bad("every question needs one answer")
        key = " ".join(words(" ".join(r["questions"])))
        if (key, r["staff_group"]) in seen:
            bad("same question as an earlier line")
        seen.add((key, r["staff_group"]))
        if any(too_close(q, test) for q in r["questions"]):
            bad("too close to a test question: ask about something else, or drop it")
        if (r["kind"] == "not_covered") == bool(r["clauses"]):
            bad("only not_covered may be without a clause")
        if r["kind"] == "not_covered":
            continue
        unusable = [i for i in r["clauses"] if i not in clauses or not usable(clauses[i], held_out)]
        if unusable:
            bad(f"clause cannot be used: {unusable}")
            continue
        cited = [clauses[i] for i in r["clauses"]]
        groups = {c["staff_group"] for c in cited}
        if len(groups) > 1:
            groups -= {"all"}
        if groups != ({"senior", "junior"} if r["staff_group"] == "both" else {r["staff_group"]}):
            bad(f"is for {r['staff_group']} staff but uses {sorted(groups)} rules")
        source = " ".join(f"{c['lead_in']} {c['text']} {c['section']}" for c in cited)
        extra = numbers(" ".join(r["answers"])) - numbers(source) - numbers(" ".join(r["questions"])) \
            - numbers(" ".join(r.get("worked_out", [])))
        if extra:
            bad(f"numbers not in the clause: {sorted(extra)}")
        copied = runs(" ".join(r["questions"]), COPIED) & set().union(*(runs(f"{c['lead_in']} {c['text']}", COPIED) for c in cited))
        if copied:
            bad(f"question copies the clause: {' '.join(min(copied))}")
    return found


def read_test(questions):
    return [(runs(q), rare(q)) for t in questions for q in t["questions"]]


def main():
    clauses, (questions, held_out) = load("second")[1], off_limits()
    test, failed = read_test(questions), False
    for path in sys.argv[1:]:
        records = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
        found = problems(records, clauses, held_out, test)
        print(f"{path}: {len(records)} examples {dict(Counter(r.get('kind') for r in records))}; "
              f"{len({i for r in records for i in r.get('clauses', [])})} clauses used; {len(found)} problems")
        for n, what in found:
            print(f"  line {n}: {what}")
        failed |= bool(found)
    sys.exit(failed)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
