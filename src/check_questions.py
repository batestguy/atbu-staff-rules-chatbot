"""Check the drafted test questions against the clauses before the owner reads them.

    .venv\\Scripts\\python.exe src\\check_questions.py

Reads eval/private/test_questions.jsonl and eval/private/held_out.txt (never in git). Stops with a list of problems.
It checks numbers and references. It cannot tell whether an answer is right: that is the owner's job.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = ROOT / "eval" / "private"
COUNTS = {"fact": 50, "held_out": 30, "situation": 30, "not_covered": 30, "follow_up": 10}      # docs/PLAN.md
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
        missing = [i for i in q["clauses"] if i not in clauses]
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
        kept_out = [held_out(i) for i in q["clauses"]]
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


def load():
    clauses = {c["id"]: c for c in map(json.loads, (ROOT / "data" / "processed" / "clauses.jsonl")
                                       .read_text(encoding="utf-8").splitlines())}
    questions = [json.loads(line) for line in (PRIVATE / "test_questions.jsonl").read_text(encoding="utf-8").splitlines()]
    return questions, clauses, read_held_out((PRIVATE / "held_out.txt").read_text(encoding="utf-8"))


def main():
    questions, clauses, held_out = load()
    found = problems(questions, clauses, held_out)
    print(f"{len(questions)} questions; {len({i for q in questions for i in q['clauses']})} clauses used; "
          f"{sum(map(held_out, clauses))} of {len(clauses)} clauses kept out of training")
    print("\n".join(found) or "no problems found")
    sys.exit(bool(found))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
