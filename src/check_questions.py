"""Check the drafted test questions against the clauses before the owner reads them.

    .venv\\Scripts\\python.exe src\\check_questions.py [second]

There are two tests: the staff rules (locked, eval/private/) and the six other documents (eval/private/second/). Neither is in git.
Reads test_questions.jsonl and held_out.txt of one of them. Stops with a list of problems.
It checks numbers and references. It cannot tell whether an answer is right: that is for the owner (first test) or the AI judges (second).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = ROOT / "eval" / "private"
COUNTS = {"fact": 50, "held_out": 30, "situation": 30, "not_covered": 30, "follow_up": 10}      # docs/PLAN.md
SECOND = {"fact": 40, "held_out": 20, "situation": 15, "not_covered": 20, "follow_up": 5}
TESTS = {"first": (PRIVATE, COUNTS), "second": (PRIVATE / "second", SECOND)}
WORDS = {w: str(n) for n, w in enumerate("two three four five six seven eight nine ten eleven twelve".split(), 2)}
COPIED = 7      # this many words in a row from the clause is copying, not new wording


def numbers(text):
    """Every number in the text, written one way: 'N50, 000.00' and '50,000' are both 50000, 'six' is 6."""
    text = re.sub(r"(?<=\d),\s?(?=\d{3})", "", text.lower())
    text = re.sub(r"(\d)\.00\b", r"\1", text)
    text = re.sub(r"one hundred thousand", "100000", text)
    text = re.sub(r"\bone(?=[ -](?:month|year|week|third|half|grade))", "1", text)
    text = re.sub(r"\b(" + "|".join(WORDS) + r")\b", lambda m: WORDS[m[1]], text)
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+", text)}


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def problems(questions, clauses, held_out, counts=COUNTS):
    found = []
    for kind, wanted in counts.items():
        have = sum(q["type"] == kind for q in questions)
        if have != wanted:
            found.append(f"{kind}: {have} questions, the plan says {wanted}")
    seen = set()
    for q in questions:
        def bad(what):
            found.append(f"{q['id']}: {what}")
        key = " ".join(words(" ".join(q["questions"])))
        if key in seen:
            bad("asked twice")
        seen.add(key)
        if len(q["questions"]) != len(q["answers"]):
            bad("a question has no answer")
        also = q.get("also", [])        # other rules that say the same, so an answer resting on one of them is right too
        missing = [i for i in q["clauses"] + also if i not in clauses]
        if missing:
            bad(f"no such clause {missing}")
            continue
        if (q["type"] == "not_covered") == bool(q["clauses"]):
            bad("only 'not covered' questions may be without a clause")
        if q["type"] == "not_covered":
            continue
        cited = [clauses[i] for i in q["clauses"]]
        if any(c["off_page"] for c in cited):
            bad("uses a clause that is cut off at the page edge")
        groups = {c["staff_group"] for c in cited}
        if groups != ({"senior", "junior"} if q["staff_group"] == "both" else {q["staff_group"]}):
            bad(f"is for {q['staff_group']} staff but uses {sorted(groups)} rules")
        kept_out = [held_out(i) for i in q["clauses"] + also]
        if q["type"] == "held_out" and not all(kept_out) or q["type"] != "held_out" and any(kept_out):
            bad("mixes up clauses kept out of training and clauses used in it")
        answer, source = " ".join(q["answers"]), " ".join(f"{c['lead_in']} {c['text']}" for c in cited)
        extra = numbers(answer) - numbers(source) - numbers(" ".join(q["worked_out"]))
        if extra:
            bad(f"numbers not in the clause: {sorted(extra)}")
        for fact in q["key_facts"]:
            if not any(f.lower() in answer.lower() for f in fact.split("|")):
                bad(f"key fact missing from the answer: {fact}")
        if not q["key_facts"]:
            bad("has no key fact to mark by")
        text, asked = words(source), words(" ".join(q["questions"]))
        runs = {tuple(text[i:i + COPIED]) for i in range(len(text) - COPIED + 1)}
        copied = [" ".join(asked[i:i + COPIED]) for i in range(len(asked) - COPIED + 1)
                  if tuple(asked[i:i + COPIED]) in runs]
        if copied:
            bad(f"question copies the clause: {copied[0]}")
    return found


def read_held_out(text):
    rules = [line.split(" ", 1) for line in text.splitlines() if line.strip() and not line.startswith("#")]

    def held_out(clause_id):
        doc, section = clause_id.split(":", 1)
        return any(doc == d and re.fullmatch(p, section) for d, p in rules)
    return held_out


def load(test="first"):
    """The second test may use only rules the search can show, from any document; the first knows the staff rules alone."""
    folder = TESTS[test][0]
    if test == "first":
        rules = map(json.loads, (ROOT / "data" / "processed" / "clauses.jsonl").read_text(encoding="utf-8").splitlines())
    else:
        from search import can_be_shown, documents, read_clauses
        rules = filter(can_be_shown, read_clauses(documents()))
    questions = [json.loads(line) for line in (folder / "test_questions.jsonl").read_text(encoding="utf-8").splitlines()]
    return questions, {c["id"]: c for c in rules}, read_held_out((folder / "held_out.txt").read_text(encoding="utf-8"))


def off_limits():
    """For training: the questions of both tests, and whether a clause is kept out of training by either."""
    loaded = [load(t) for t, (folder, _) in TESTS.items() if (folder / "test_questions.jsonl").exists()]
    return [q for questions, _, _ in loaded for q in questions], lambda i: any(held_out(i) for _, _, held_out in loaded)


def main():
    test = sys.argv[1] if len(sys.argv) > 1 else "first"
    questions, clauses, held_out = load(test)
    found = problems(questions, clauses, held_out, TESTS[test][1])
    print(f"{len(questions)} questions; {len({i for q in questions for i in q['clauses']})} clauses used; "
          f"{sum(map(held_out, clauses))} of {len(clauses)} clauses kept out of training")
    print("\n".join(found) or "no problems found")
    sys.exit(bool(found))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
