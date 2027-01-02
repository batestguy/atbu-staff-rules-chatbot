"""Reader's training set with the sums between braces. Nothing here goes into git. Plan: docs/PLAN.md, 2027-01-02 (code does the sums), end of step 3.

    .venv\\Scripts\\python.exe src\\sum_sets.py make       the rules shown with the new examples, from the search in use (about two minutes)
    .venv\\Scripts\\python.exe src\\sum_sets.py join       writes data/processed/train_search_sums/ (seconds)
    .venv\\Scripts\\python.exe src\\sum_sets.py questions  the 40 new test questions as Reader sees them, for src/number_answers.py (about two minutes)

join starts from the set of the run numbers-2B-3407 (src/number_sets.py) and stops if that file, or the practice set, has changed. Then
    the examples in the new form take the place of the old ones, with the same rules shown, in the same place;
    these leave: sums that could not be marked, all examples with a sum on a rule set aside for the new test, and what a judge or the assistant took out;
    the new examples that were passed are added.
The declines stay as they are. Every sum is done once more from the question and all the rules shown, as it will be when Reader writes one.
"""
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict

from check_questions import ROOT, off_limits
from number_sets import NEW as OLD, every_clause, read, write
from prompts import with_source
from reader_sets import answered, messages
from sums import SUM, settle

NEW, SEED = ROOT / "data" / "processed" / "train_search_sums", 20270106
GIVEN = {"reader_train": "3f5b97731ab2708307c83ebd12b8d661fa38a8cdea316ee075e13598fb5690b4", "reader_practice": "53091071f2aedfa98d1eafe9f5168e331d935ce5a26ad8823c4e94cea9c77a28"}
ADDED = ("new_sums", "new_none")


def asked(row):
    """The questions of a training row, without the rules before the first."""
    said = [m["content"] for m in row["messages"] if m["role"] == "user"]
    return (said[0].rsplit("\n\nQUESTION: ", 1)[1], *said[1:])


def answers(row):
    return tuple(m["content"] for m in row["messages"] if m["role"] == "assistant")


def put(row, new):
    """The row with other answers."""
    left = iter(new)
    return {**row, "messages": [{**m, "content": next(left)} if m["role"] == "assistant" else m for m in row["messages"]]}


def swap(rows, changed, gone, clauses):
    """(the rows with the new answers and without those that leave, {'changed': records found, 'gone': records found}). A record: clauses, questions, old answers in "was"."""
    sourced = lambda r, a: tuple(with_source(x, [clauses[i] for i in r["clauses"]]) for x in a)
    new = {(tuple(r["questions"]), sourced(r, r["was"])): sourced(r, r["answers"]) for r in changed}
    out_ = {(tuple(r["questions"]), sourced(r, r.get("was") or r["answers"])) for r in gone}
    if out_ & set(new):
        raise ValueError("an example is to change and to leave")
    out, seen = [], {"changed": Counter(), "gone": Counter()}
    for row in rows:
        k = (asked(row), answers(row))
        if k in out_:
            seen["gone"][k] += 1
            continue
        if k in new:
            seen["changed"][k] += 1
            row = put(row, new[k])
        out.append(row)
    return out, seen, {"changed": set(new) - set(seen["changed"]), "gone": out_ - set(seen["gone"])}


def sums_hold(row):
    """How many sums the row holds; an error if one cannot be done from what Reader is shown."""
    shown, n = "", 0
    for m in row["messages"]:
        if m["role"] == "user":
            shown += " " + m["content"]
        elif m["role"] == "assistant":
            settle(m["content"], shown)
            n += len(SUM.findall(m["content"]))
    return n


def those_to_leave():
    """Examples with a sum that cannot stay: {why: records}."""
    from judge_numbers import TRAIN, kept
    from judge_training import lines
    from mark_sums import older
    from sum_examples import FOLDER, passed
    aside = json.loads((FOLDER / "aside.json").read_text(encoding="utf-8"))
    shut, names = {*aside["rules"], *aside["and their relatives"]}, set(json.loads((FOLDER / "older_out.json").read_text(encoding="utf-8")))
    fine = {r["questions"][0] for _, r in passed()}
    return {"on a rule of the new test": [r for f in TRAIN for r in kept(f) if r["sort"] == "sum" and shut & set(r["clauses"])] + [r for r in older() if r["questions"][0] in names],
            "could not be marked": [r for f in ("unmarked", "older_unmarked") for r in lines(FOLDER / f"{f}.jsonl")],
            "taken out by the judges": [r for f in ("marked", "older_marked") for r in lines(FOLDER / f"{f}.jsonl") if r["questions"][0] not in fine]}


def searched(records):
    """What answered() of src/reader_sets.py needs: the rules the search finds for each record, the rules, their close relatives, those never to be shown."""
    from search import open_search, query
    from tune_search import relatives
    live, held = open_search(), off_limits()[1]
    clauses, ids, close = {c["id"]: c for c in live.clauses}, [c["id"] for c in live.clauses], defaultdict(set)
    for a, b in relatives(live.clauses):
        close[a].add(b)
        close[b].add(a)
    near = {b for a in close if held(a) for b in close[a]}
    return [[ids[i] for i in live.ranked(query(r["questions"]))] for r in records], clauses, close, lambda i: held(i) or i in near


def make():
    from sum_examples import passed
    rng, records = random.Random(SEED), [r for f, r in passed() if f in ADDED]
    found, clauses, close, never = searched(records)
    rows = [(answered(r, f, clauses, close, never, rng), r) for r, f in zip(records, found)]
    NEW.mkdir(exist_ok=True)
    print(write(NEW / "new_rows.jsonl", [{"rules": m[0], "questions": m[1], "answers": m[2], "needed": r["clauses"], "kind": r["kind"], "sort": r["sort"]} for m, r in rows]))
    print("the search itself had every needed rule in its first 8 for", sum(set(r["clauses"]) <= set(f[:8]) for r, f in zip(records, found)), "of", len(records))


def questions():
    """The 40 new test questions with the rules the search returns, needed ones put in if missed, as was done for the 40 older ones."""
    from number_sets import rows_for
    from sum_examples import records_of
    records = records_of("questions")
    found, clauses, close, never = searched(records)
    answers, _ = rows_for(records, found, clauses, close, never, random.Random(SEED), 0)
    print(write(NEW / "questions_answers.jsonl", answers))
    print(write(NEW / "questions.jsonl", [{"messages": messages(r, clauses)} for r in answers]))
    print("the search itself had every needed rule in its first 8 for", sum(set(r["clauses"]) <= set(f[:8]) for r, f in zip(records, found)), "of", len(records))


def join():
    from sum_examples import passed
    for name, sum_ in GIVEN.items():
        if hashlib.sha256((OLD / f"{name}.jsonl").read_bytes()).hexdigest() != sum_:
            sys.exit(f"{name}.jsonl is not the file the run numbers-2B-3407 was given. Nothing written.")
    clauses, leave, good = every_clause(), those_to_leave(), passed()
    changed, added = [r for f, r in good if f not in ADDED], read(NEW / "new_rows.jsonl")
    if [(r["questions"], r["answers"]) for r in added] != [(r["questions"], [with_source(a, [clauses[i] for i in r["clauses"]]) for a in r["answers"]]) for f, r in good if f in ADDED]:
        sys.exit("The new examples have changed since make. Run it again.")
    before = read(OLD / "reader_train.jsonl")
    rows, seen, missing = swap(before, changed, [r for some in leave.values() for r in some], clauses)
    there = {asked(r) for r in before}
    if missing["changed"] or any(q in there for q, _ in missing["gone"]):      # one that should leave may never have been in
        sys.exit(f"Not found in the training set, or with another answer: {missing}")
    extra = [{"messages": messages(r, clauses)} for r in added]
    random.Random(SEED).shuffle(extra)
    rows += extra                                             # the trainer shuffles
    n = [sums_hold(r) for r in rows]
    NEW.mkdir(exist_ok=True)
    report = {"seed": SEED, "before": len(before), "changed": sum(seen["changed"].values()), "left": sum(seen["gone"].values()), "to leave, by reason": {k: len(v) for k, v in leave.items()}, "of these never in": len(missing["gone"]),
              "added": dict(Counter(r["sort"] for r in added)), "after": len(rows), "with a sum": sum(map(bool, n)), "sums": sum(n),
              "files": {"reader_train": write(NEW / "reader_train.jsonl", rows), "reader_practice": write(NEW / "reader_practice.jsonl", read(OLD / "reader_practice.jsonl"))}}
    assert report["files"]["reader_practice"]["sha256"] == GIVEN["reader_practice"]
    (NEW / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    steps = {"make": make, "join": join, "questions": questions}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    steps[sys.argv[1]]()
