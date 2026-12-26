"""Make the page on which the owner checks 100 random training examples: data/processed/train/sample.html (never in git).

    .venv\\Scripts\\python.exe src\\sample_page.py                          # make the page
    .venv\\Scripts\\python.exe src\\sample_page.py example_checks.json      # read the marks

Fixed in docs/PLAN.md before any result: more than 5 wrong means the drafting is fixed and a new 100 is drawn.
"""
import json
import random
import sys
from pathlib import Path

import question_page
from build_training import OUT
from check_questions import load
from check_training import rare

SAMPLE, SEED, LIMIT = 100, 20261226, 5
TITLES = {"fact": "Plain facts", "situation": "Real-life situations", "compare": "Senior and junior compared",
          "clarify": "It asks back first", "follow_up": "Conversations", "not_covered": "Not covered by the rules"}


def pick(records, n=SAMPLE):
    """A random n, in the form the question page expects."""
    out = []
    for i, r in enumerate(random.Random(SEED).sample(records, n), 1):
        searched = sorted((w for w in rare(" ".join(r["questions"])) if len(w) > 3), key=lambda w: (-len(w), w))[:3]
        out.append({**r, "id": f"ex-{i:03d}", "type": r["kind"], "checked_by_owner": False, "searched": searched or ["zzz"]})
    return out


def page(chosen, clauses):
    question_page.TITLES = TITLES
    text = question_page.build(chosen, clauses)
    return text.replace("Check the test questions", "Check 100 training examples").replace("question_checks.json", "example_checks.json")


def shown(text):
    """The examples as they stand on a finished page: id, title and wording. The rule beside them is cut to fit."""
    start = text.index("const ALL=") + len("const ALL=")
    return [(q["id"], q["title"], q["talk"]) for q in json.JSONDecoder().raw_decode(text[start:])[0]]


def verdict(chosen, saved, marked_page, clauses):
    """Marks count only if they were made on this page and it shows, word for word, the examples in the training set."""
    if saved["stamp"] not in marked_page or shown(marked_page) != shown(page(chosen, clauses)):
        raise ValueError("these marks belong to another sample")
    marks = {q["id"]: saved["marks"].get(q["id"], {}) for q in chosen}
    wrong = [i for i, m in marks.items() if m.get("result") == "wrong"]
    left = [i for i, m in marks.items() if not m.get("result")]
    return wrong, left, ("not finished" if left else "passed" if len(wrong) <= LIMIT else "failed: fix the drafting and draw again")


def main():
    _, clauses, _ = load()
    chosen = pick([json.loads(line) for line in (OUT / "kept.jsonl").read_text(encoding="utf-8").splitlines()])
    if len(sys.argv) == 1:
        (OUT / "sample.html").write_text(page(chosen, clauses), encoding="utf-8", newline="\n")
        print(OUT / "sample.html")
        return
    saved = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    wrong, left, result = verdict(chosen, saved, (OUT / "sample.html").read_text(encoding="utf-8"), clauses)
    print(f"{len(wrong)} wrong, {len(left)} not marked: {result}")
    if left:
        print("not marked:", ", ".join(left))
    for q in chosen:
        if q["id"] in wrong:
            print(q["id"], q["questions"], q["answers"], saved["marks"][q["id"]].get("note", ""))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
