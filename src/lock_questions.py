"""Record the owner's marks on the test questions, and lock the test once every answer is checked.

    .venv\\Scripts\\python.exe src\\lock_questions.py question_checks.json     # copy the marks in, list what to fix
    .venv\\Scripts\\python.exe src\\lock_questions.py --lock                   # freeze the test

A mark belongs to the exact wording of the question, its answer and its clauses. If any of them changes, the
question counts as unchecked again and comes back on the checking page (src/question_page.py).
The owner decided on 2026-12-26 that an AI judge checks all 150 answers and the owner checks a chosen part of them
(eval/private/judged.json). The lock records how many were checked by whom.
Locking writes eval/test_lock.json, which is public: checksums and counts only, no question text.
"""
import datetime
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from check_questions import PRIVATE, ROOT, load, problems
from question_page import NOBODY, is_checked, mark_of, read_judged, stamp, to_check

LOCK = ROOT / "eval" / "test_lock.json"
FILES = ("test_questions.jsonl", "held_out.txt")


def merge(questions, clauses, saved, judged=NOBODY):
    """Copy the marks in. Return (marked wrong, marked right but with a note, still unchecked), as lists of ids."""
    if saved["stamp"] != stamp(questions):
        raise ValueError("the questions have changed since these marks were made, so they may not fit")
    marks = saved["marks"]
    unknown = sorted(set(marks) - {q["id"] for q in questions})
    if unknown:
        raise ValueError(f"marks for questions that do not exist: {unknown}")
    for q in questions:
        result = marks.get(q["id"], {}).get("result")
        if result:
            q["checked_by_owner"] = mark_of(q, clauses) if result == "right" else False
    wrong = [i for i, m in marks.items() if m.get("result") == "wrong"]
    noted = [i for i, m in marks.items() if m.get("result") != "wrong" and m.get("note", "").strip()]
    return wrong, noted, [q["id"] for q in to_check(questions, clauses, judged)]


def why_not_lock(questions, clauses, held_out, judged=NOBODY, **counts):
    unchecked = [q["id"] for q in to_check(questions, clauses, judged)]
    return problems(questions, clauses, held_out, **counts) + ([f"not checked by the owner: {unchecked}"] if unchecked else [])


def checksums(folder=PRIVATE):
    return {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in FILES}


def verify(lock=LOCK, folder=PRIVATE):
    """For the final run: stop if the test is not locked, or is not the one that was locked."""
    if not lock.exists():
        raise ValueError("the test is not locked")
    if json.loads(lock.read_text(encoding="utf-8"))["sha256"] != checksums(folder):
        raise ValueError("the test has changed since it was locked")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if LOCK.exists():
        sys.exit("The test is already locked. Nothing changed.")
    (questions, clauses, held_out), judged = load(), read_judged()
    if sys.argv[1] == "--lock":
        found = why_not_lock(questions, clauses, held_out, judged)
        if found:
            sys.exit("Not locked.\n" + "\n".join(found))
        owner = sum(is_checked(q, clauses) for q in questions)
        LOCK.write_text(json.dumps({"locked_on": datetime.date.today().isoformat(), "sha256": checksums(),
                                    "checked_by_owner": owner, "checked_by_ai_judge_only": len(questions) - owner,
                                    "questions": dict(Counter(q["type"] for q in questions))}, indent=1) + "\n",
                        encoding="utf-8", newline="\n")
        verify()
        sys.exit(f"Locked {len(questions)} questions. Commit {LOCK.relative_to(ROOT)}.")
    saved = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    try:
        wrong, noted, unchecked = merge(questions, clauses, saved, judged)
    except ValueError as e:
        sys.exit(f"Nothing saved: {e}")
    (PRIVATE / "test_questions.jsonl").write_text(
        "".join(json.dumps(q, ensure_ascii=False) + "\n" for q in questions), encoding="utf-8", newline="\n")
    (PRIVATE / "question_checks.json").write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{sum(is_checked(q, clauses) for q in questions)} checked by the owner, {len(unchecked)} still to check")
    for title, ids in (("needs a change", wrong), ("has a note but was not marked wrong, read it", noted)):
        for i in ids:
            print(f"{title}: {i}: {saved['marks'][i].get('note', '')}")
    print(f"not marked: {[i for i in unchecked if i not in wrong]}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
