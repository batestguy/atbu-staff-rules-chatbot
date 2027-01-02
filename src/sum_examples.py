"""Examples and test questions for sums done by code (src/sums.py). Plan: docs/PLAN.md, 2027-01-02. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\sum_examples.py aside            draws the rules kept for the new test, once, before anything is written
    .venv\\Scripts\\python.exe src\\sum_examples.py check questions  the 40 new test questions: 30 with a sum, 10 with a number but no sum
    .venv\\Scripts\\python.exe src\\sum_examples.py sheets questions two sheets for two AI judges, with the spoiled copies in planted_questions.jsonl
    .venv\\Scripts\\python.exe src\\sum_examples.py mark questions   after they have written judge/questions_<sheet>_<judge>.json

Works in data/processed/train_sums/. One record per line as for src/number_examples.py. "sort" is sum or none, and "sums" holds the sums of the
answer, in order, as Reader would have to write them: they are done by the calculator and every result must stand in the answer.
No example with a sum may rest on a rule set aside, nor on a close relative of one.
"""
import json
import random
import sys
from collections import Counter

from check_questions import ROOT
from check_training import problems, rare, read_test, runs, too_close
from judge_numbers import TEST, TRAIN, bare, kept, verdicts
from judge_questions import read, write
from judge_training import lines, sheets
from number_examples import FOLDER as OLDER
from number_examples import close_to, material
from sums import Unreadable, numbers_in, plain, worked
from tune_search import groups, relatives

FOLDER = OLDER.parent / "train_sums"
SEED, FAMILIES, WANTED = 20270103, 25, {"sum": 30, "none": 10}
SHEETS, FILLED = {"questions": "12"}, 20        # examples passed before that are added to each sheet, so that spoiled copies are not half of it
key_at = lambda name, s: ROOT / ".tmp" / f"sum_judge_key_{name}_{s}.json"


def draw(rules, pairs, seed=SEED, n=FAMILIES):
    """Whole families of close relatives, at random, from the rules that the sums we have rest on."""
    return sorted(i for family in random.Random(seed).sample(sorted(map(sorted, groups(sorted(rules), pairs))), n) for i in family)


def given(record, clauses):
    return plain(" ".join([*record["questions"], *(f"{clauses[i].get('lead_in') or ''} {clauses[i]['text']}" for i in record["clauses"])]))


def sum_faults(record, clauses):
    """Sums that the calculator refuses, or whose result the answer does not give. 'less than' and its like need not stand there."""
    out, known, answer = [], given(record, clauses), plain(" ".join(record["answers"]))
    for s in record["sums"]:
        try:
            result = worked(s, known)
        except Unreadable as e:
            out.append(f"sum refused: {e}")
            continue
        known += f" | {plain(result)}"
        if not numbers_in(result) <= numbers_in(answer):
            out.append(f"{s} gives {result}, which is not in the answer")
    if (record["sort"] == "sum") != bool(record["sums"]):
        out.append("sort and sums do not agree")
    return out


def deal(records, planted, fill, names, seed=SEED):
    """({sheet: records}, {sheet: spoiled copies}): evenly. sheets() then moves an original away from its own spoiled copy."""
    rng, by = random.Random(seed), {r["questions"][0]: r for r in records}
    spoiled = rng.sample(planted, len(planted))
    rest = [r for q, r in by.items() if q not in {p["of"] for p in planted}]
    rng.shuffle(rest)
    k = len(names)
    return ({s: [by[p["of"]] for p in spoiled[n::k]] + rest[n::k] + fill[n::k] for n, s in enumerate(names)}, {s: spoiled[n::k] for n, s in enumerate(names)})


def make_sheets(name):
    folder, names, records, planted = FOLDER / "judge", SHEETS[name], lines(FOLDER / f"{name}.jsonl"), lines(FOLDER / f"planted_{name}.jsonl")
    if list(folder.glob(f"{name}_?_[ab].json")):
        sys.exit("Judging has begun already. Nothing changed.")
    if {p["of"] for p in planted} - {r["questions"][0] for r in records} or len({p["of"] for p in planted}) < len(planted):
        sys.exit("A spoiled copy has no original or two.")
    folder.mkdir(exist_ok=True)
    fill = random.Random(SEED).sample([r for f in TRAIN for r in kept(f)], FILLED * len(names))
    dealt = deal([bare(r) for r in records], [{**p, "example": bare(p["example"])} for p in planted], [bare(r) for r in fill], names)
    for s, (sheet, key) in sheets(*dealt, material()[0]).items():
        (folder / f"{name}_{s}.txt").write_text(sheet, encoding="utf-8", newline="\n")
        write(key_at(name, s), key)
        print(f"{name}_{s}.txt: {len(key)} items, {sum('planted' in k for k in key.values())} of them planted, {len(sheet)} characters, {len(sheet.splitlines())} lines")


def mark(name):
    names, mine = SHEETS[name], {r["questions"][0] for r in lines(FOLDER / f"{name}.jsonl")}
    dropped, report = verdicts({s: read(key_at(name, s), None) for s in names}, {(s, j): read(FOLDER / "judge" / f"{name}_{s}_{j}.json", None) for s in names for j in "ab"})
    for r in report:
        print(r)
    if not all(r["counted"] for r in report):
        sys.exit("A judge missed too much. Give that sheet to a new agent.")
    write(FOLDER / "judge" / f"{name}_report.json", {"sheets": report, "rejected": {q: w for q, w in dropped.items() if q in mine}, "rejected though passed before": {q: w for q, w in dropped.items() if q not in mine}})
    print(len([q for q in dropped if q in mine]), "of", len(mine), "rejected:")
    for q, why in dropped.items():
        print(" -" if q in mine else " (passed before)", q, why)


def main(step, name=None):
    if step in ("sheets", "mark"):
        return make_sheets(name) if step == "sheets" else mark(name)
    clauses, tests, held, practice, free, _ = material()
    pairs, path = relatives(list(clauses.values())), FOLDER / "aside.json"
    if step == "aside":
        if path.exists():
            sys.exit(f"{path} is there already. It is drawn once.")
        FOLDER.mkdir(exist_ok=True)
        rules = {i for f in TRAIN for r in kept(f) if r["sort"] == "sum" for i in r["clauses"]}
        mine = draw(rules, [p for p in pairs if set(p) <= rules])
        path.write_text(json.dumps({"seed": SEED, "rules": mine, "and their relatives": sorted(close_to(mine, pairs) - set(mine))}, indent=1), encoding="utf-8")
        print(len(mine), "rules set aside of", len(rules), "|", dict(Counter(clauses[i]["doc_id"] for i in mine)))
        return
    aside, records = set(json.loads(path.read_text(encoding="utf-8"))["rules"]), lines(FOLDER / f"{name}.jsonl")
    seen = [q for f in (*TRAIN, TEST) for r in lines(OLDER / f"{f}.jsonl") for q in r["questions"]] + [q for r in practice for q in r["questions"]]
    asked = [(runs(q), rare(q)) for q in seen]
    found = problems(records, clauses, held, read_test(tests))
    for n, r in enumerate(records, 1):
        found += [(n, f) for f in sum_faults(r, clauses)]
        found += [(n, f"rule not set aside for the test: {i}") for i in r["clauses"] if i not in aside or i not in free]
        found += [(n, "too close to an example or a question we have")] * any(too_close(q, asked) for q in r["questions"])
    have = Counter(r["sort"] for r in records)
    print(len(records), "questions", dict(have), "on", len({i for r in records for i in r["clauses"]}), "rules |", len(found), "problems")
    for n, what in sorted(found):
        print(f"  line {n}: {what}")
    if found or have != Counter(WANTED):
        sys.exit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] != ["aside"] and not (len(sys.argv) == 3 and sys.argv[1] in ("check", "sheets", "mark") and sys.argv[2] in SHEETS):
        sys.exit(__doc__)
    main(*sys.argv[1:])
