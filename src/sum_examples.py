"""Examples and test questions for sums done by code (src/sums.py). Plan: docs/PLAN.md, 2027-01-02. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\sum_examples.py aside            draws the rules kept for the new test, once, before anything is written
    .venv\\Scripts\\python.exe src\\sum_examples.py check questions  the 40 new test questions: 30 with a sum, 10 with a number but no sum
    .venv\\Scripts\\python.exe src\\sum_examples.py sheets questions two sheets for two AI judges, with the spoiled copies in planted_questions.jsonl
    .venv\\Scripts\\python.exe src\\sum_examples.py mark questions   after they have written judge/questions_<sheet>_<judge>.json
    the same three with "examples"                                    what Reader is to learn from: the files in EXAMPLES, with planted_examples.jsonl
    .venv\\Scripts\\python.exe src\\sum_examples.py page examples    30 passed examples at random, for the owner to read
    sheets and mark with "mended"                                     the answers in mended.json alone, hidden among passed examples and spoiled copies

Works in data/processed/train_sums/. One record per line as for src/number_examples.py. "sort" is sum or none, and "sums" holds the sums of the
answer, in order, as Reader would have to write them: they are done by the calculator and every result must stand in the answer.
No example with a sum may rest on a rule set aside, nor on a close relative of one.
mended.json holds sentences added after the judging: {question: {"was": the judged answer, "add": the sentence}}. The files themselves stay as they were made,
so that a rerun gives the same; a mended answer may be used only when two judges have passed it in its new wording.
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
from mark_sums import left_over
from number_examples import close_to, material
from sums import SUM, Unreadable, numbers_in, plain, settle, worked
from tune_search import groups, relatives

FOLDER = OLDER.parent / "train_sums"
SEED, FAMILIES, WANTED = 20270103, 25, {"sum": 30, "none": 10}
SHEETS, FILLED = {"questions": "12", "examples": "123", "mended": "1"}, {"questions": 20, "examples": 0}        # examples passed before that are added to each sheet, so that spoiled copies are not half of it
EXAMPLES, READ = ("marked", "older_marked", "new_sums", "new_none"), 30
key_at = lambda name, s: ROOT / ".tmp" / f"sum_judge_key_{name}_{s}.json"


def draw(rules, pairs, seed=SEED, n=FAMILIES):
    """Whole families of close relatives, at random, from the rules that the sums we have rest on."""
    return sorted(i for family in random.Random(seed).sample(sorted(map(sorted, groups(sorted(rules), pairs))), n) for i in family)


def mend(records, mended):
    """The records with the added sentences. An answer that is no longer the one that was mended stops everything."""
    out = []
    for r in records:
        if m := mended.get(r["questions"][0]):
            if r["answers"] != [m["was"]]:
                raise ValueError(f"mended.json was written for another answer: {r['questions'][0]}")
            r = {**r, "answers": [f"{m['was']} {m['add']}"]}
        out.append(r)
    return out


def mended():
    return read(FOLDER / "mended.json", {})


def records_of(name):
    if name == "mended":
        return [r for r in records_of("examples") if r["questions"][0] in mended()]
    if name in EXAMPLES:
        return mend(lines(FOLDER / f"{name}.jsonl"), mended())
    return [r for f in EXAMPLES for r in records_of(f)] if name == "examples" else lines(FOLDER / f"{name}.jsonl")


def among_passed(records, planted, others, n=20, seed=SEED):
    """(records and n passed examples, n spoiled copies) for one sheet: no rule of the records, and no question twice."""
    rng, mine = random.Random(seed), {i for r in records for i in r["clauses"]}
    spoiled = rng.sample([p for p in planted if not mine & set(p["example"]["clauses"])], n)
    gone = {q for p in spoiled for q in (p["of"], p["example"]["questions"][0])}
    return records + rng.sample([r for r in others if not mine & set(r["clauses"]) and r["questions"][0] not in gone], n), spoiled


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
    folder, names, records, planted = FOLDER / "judge", SHEETS[name], records_of(name), lines(FOLDER / f"planted_{'examples' if name == 'mended' else name}.jsonl")
    if list(folder.glob(f"{name}_?_[ab].json")):
        sys.exit("Judging has begun already. Nothing changed.")
    if name == "mended":
        mixed, spoiled = among_passed(records, planted, [r for _, r in passed()])
        return put_sheets(name, {"1": [bare(r) for r in mixed]}, {"1": [{**p, "example": bare(p["example"])} for p in spoiled]})
    if {p["of"] for p in planted} - {r["questions"][0] for r in records} or len({p["of"] for p in planted}) < len(planted):
        sys.exit("A spoiled copy has no original or two.")
    fill = random.Random(SEED).sample([r for f in TRAIN for r in kept(f)], FILLED[name] * len(names))
    put_sheets(name, *deal([bare(r) for r in records], [{**p, "example": bare(p["example"])} for p in planted], [bare(r) for r in fill], names))


def put_sheets(name, examples, planted):
    folder = FOLDER / "judge"
    folder.mkdir(exist_ok=True)
    for s, (sheet, key) in sheets(examples, planted, material()[0]).items():
        (folder / f"{name}_{s}.txt").write_text(sheet, encoding="utf-8", newline="\n")
        write(key_at(name, s), key)
        print(f"{name}_{s}.txt: {len(key)} items, {sum('planted' in k for k in key.values())} of them planted, {len(sheet)} characters, {len(sheet.splitlines())} lines")


def mark(name):
    names, mine = SHEETS[name], {r["questions"][0] for r in records_of(name)}
    dropped, report = verdicts({s: read(key_at(name, s), None) for s in names}, {(s, j): read(FOLDER / "judge" / f"{name}_{s}_{j}.json", None) for s in names for j in "ab"})
    for r in report:
        print(r)
    if not all(r["counted"] for r in report):
        sys.exit("A judge missed too much. Give that sheet to a new agent.")
    more = {"passed": {r["questions"][0]: r["answers"] for r in records_of(name) if r["questions"][0] not in dropped}} if name == "mended" else {}
    write(FOLDER / "judge" / f"{name}_report.json", {**more, "sheets": report, "rejected": {q: w for q, w in dropped.items() if q in mine}, "rejected though passed before": {q: w for q, w in dropped.items() if q not in mine}})
    print(len([q for q in dropped if q in mine]), "of", len(mine), "rejected:")
    for q, why in dropped.items():
        print(" -" if q in mine else " (passed before)", q, why)


def passed():
    """The examples with sums that both judges passed: (file, record). judge/examples_out.json holds those taken out later, with the reason.
    A mended one counts only if it was passed in the words it has now."""
    out = {**read(FOLDER / "judge" / "examples_report.json", None)["rejected"], **read(FOLDER / "judge" / "examples_out.json", {})}
    new, again = mended(), read(FOLDER / "judge" / "mended_report.json", {}).get("passed", {})
    return [(f, r) for f in EXAMPLES for r in records_of(f) if (q := r["questions"][0]) not in out and (q not in new or again.get(q) == r["answers"])]


def page(records, clauses, title, name):
    import question_page
    question_page.TITLES = {"sum": "Sums, as staff will read them", "none": "A number, but no sum"}
    rows = [{**r, "id": f"sum-{n:03d}", "type": r.get("sort", "sum"), "answers": [SUM.sub(lambda m: m[2].strip(), a) for a in r["answers"]], "checked_by_owner": False, "searched": []} for n, r in enumerate(records, 1)]
    text = question_page.build(rows, clauses).replace("Check the test questions", title).replace("question_checks.json", f"{name}_checks.json")
    (FOLDER / f"{name}.html").write_text(text, encoding="utf-8", newline="\n")
    print(FOLDER / f"{name}.html")


def example_faults(records, clauses, free, shut):
    """Every sum is done again from its own sources, nothing is left outside the braces, and no example stands twice or on a rule it may not use."""
    out, seen = [], set()
    for n, r in enumerate(records, 1):
        rules = " ".join(f"{clauses[i].get('lead_in') or ''} {clauses[i]['text']} {clauses[i]['section']}" for i in r["clauses"])
        for k, a in enumerate(r["answers"], 1):
            sources = f"{' '.join(r['questions'][:k])} {rules}"
            try:
                settle(a, sources)
            except Unreadable as e:
                out.append((n, f"sum refused: {e}"))
            if SUM.search(a) and (rest := left_over(a, sources)):
                out.append((n, f"not accounted for: {rest}"))
        if (r.get("sort") == "none") == bool(SUM.search(" ".join(r["answers"]))):
            out.append((n, "sort and sums do not agree"))
        if bad := [i for i in r["clauses"] if i in shut or i not in free]:
            out.append((n, f"rule not for this set: {bad}"))
        if r["questions"][0] in seen:
            out.append((n, "the same question twice"))
        seen.add(r["questions"][0])
    return out


def main(step, name=None):
    if step in ("sheets", "mark"):
        return make_sheets(name) if step == "sheets" else mark(name)
    if step == "page":
        from check_questions import load
        chosen = random.Random(SEED).sample([r for _, r in passed()], READ)
        return page(chosen, load("second")[1], "Check 30 of the examples with sums", "thirty")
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
    drawn, records = json.loads(path.read_text(encoding="utf-8")), records_of(name)
    if name == "examples":
        found = problems([{**r, "worked_out": [*r.get("worked_out", []), *(m[0].strip("{}") for a in r["answers"] for m in SUM.finditer(a))]} for r in records], clauses, held, read_test(tests))
        found += example_faults(records, clauses, free, {*drawn["rules"], *drawn["and their relatives"]})
        mine = [(runs(q), rare(q)) for r in [*practice, *lines(FOLDER / "questions.jsonl"), *lines(OLDER / "questions.jsonl")] for q in r["questions"]]
        found += [(n, "too close to a practice question or a question with a number") for n, r in enumerate(records, 1) if any(too_close(q, mine) for q in r["questions"])]
        print(len(records), "examples on", len({i for r in records for i in r["clauses"]}), "rules |", len(found), "problems")
        for n, what in sorted(found):
            print(f"  {n}: {what} | {records[n - 1]['questions'][0][:70]}")
        return sys.exit(1) if found else None
    aside = set(drawn["rules"])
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
    if sys.argv[1:] != ["aside"] and not (len(sys.argv) == 3 and sys.argv[1] in ("check", "sheets", "mark", "page") and sys.argv[2] in SHEETS and (sys.argv[1] != "page" or sys.argv[2] == "examples")):
        sys.exit(__doc__)
    main(*sys.argv[1:])
