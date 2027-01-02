"""Two AI judges read the number examples and the 40 number questions beside their rules. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\judge_numbers.py make      # three sheets, from data/processed/train_numbers/*.jsonl and judge/planted.jsonl
    .venv\\Scripts\\python.exe src\\judge_numbers.py mark      # after the judges have written judge/<sheet>_<judge>.json
    .venv\\Scripts\\python.exe src\\judge_numbers.py page      # 30 kept examples at random, for the owner to read

The rules of judging are those of src/judge_training.py: spoiled copies mixed in, never on the sheet of their original; under 95% caught and
that judge's sheet does not count; what either judge rejects is dropped. Judges a and b get the same sheets, each sheet a new agent.
"""
import json
import random
import sys
from collections import Counter

from check_questions import ROOT, load
from judge_questions import good_judge, read, write
from judge_training import lines, score, sheets
from number_examples import FOLDER, SORTS

JUDGE, SHEETS, JUDGES = FOLDER / "judge", "123", "ab"
TRAIN, TEST = ("first", "sums", "tables", "both"), "questions"
SEED, READ = 20270102, 30
key_at = lambda s: ROOT / ".tmp" / f"number_judge_key_{s}.json"


def bare(record):
    """Without the writer's own sums: the judge works them out, and a spoiled copy cannot be told by their absence."""
    return {**record, "worked_out": []}


def deal(examples, planted, seed=SEED):
    """({sheet: examples}, {sheet: spoiled copies}), even in both. A spoiled copy and its original get the same sheet here; sheets() moves the original on."""
    rng, by = random.Random(seed), {r["questions"][0]: r for r in examples}
    spoiled = rng.sample(planted, len(planted))
    rest = [r for q, r in by.items() if q not in {p["of"] for p in planted}]
    rng.shuffle(rest)
    return ({s: [by[p["of"]] for p in spoiled[n::3]] + rest[n::3] for n, s in enumerate(SHEETS)}, {s: spoiled[n::3] for n, s in enumerate(SHEETS)})


def verdicts(keys, said):
    """({question: why either judge rejected it}, one line of report for each judge and sheet). said: {(sheet, judge): verdicts}."""
    dropped, report = {}, []
    for (s, j), v in sorted(said.items()):
        caught, planted, wrong = score(keys[s], v)
        report.append({"judge": j, "sheet": s, "items": len(keys[s]) - len(planted), "caught": len(caught), "planted": len(planted), "wrong": len(wrong), "counted": good_judge(caught, planted)})
        for q, why in wrong.items():
            dropped.setdefault(q, {})[j] = why
    return dropped, report


def kept(name):
    """The examples of a file that both judges passed."""
    passed = set(read(JUDGE / "passed.json", []))
    return [r for r in lines(FOLDER / f"{name}.jsonl") if r["questions"][0] in passed]


def main(step):
    everything = [r for f in (*TRAIN, TEST) for r in lines(FOLDER / f"{f}.jsonl")]
    if step == "make":
        if list(JUDGE.glob("?_[ab].json")):
            sys.exit("Judging has begun already. Nothing changed.")
        planted, asked = lines(JUDGE / "planted.jsonl"), [r["questions"][0] for r in everything]
        if len(set(asked)) < len(asked) or len({p["of"] for p in planted}) < len(planted) or {p["of"] for p in planted} - set(asked):
            sys.exit("A question stands twice, or a spoiled copy has no original or two.")
        clauses = load("second")[1]
        for s, (sheet, key) in sheets(*deal([bare(r) for r in everything], [{**p, "example": bare(p["example"])} for p in planted]), clauses).items():
            (JUDGE / f"sheet_{s}.txt").write_text(sheet, encoding="utf-8", newline="\n")
            write(key_at(s), key)
            print(f"sheet_{s}.txt: {len(key)} items, {sum('planted' in k for k in key.values())} of them planted, {len(sheet)} characters")
    elif step == "mark":
        keys = {s: read(key_at(s), None) for s in SHEETS}
        dropped, report = verdicts(keys, {(s, j): read(JUDGE / f"{s}_{j}.json", None) for s in SHEETS for j in JUDGES})
        for r in report:
            print(r)
        if not all(r["counted"] for r in report):
            sys.exit("A judge missed too much. Give that sheet to a new agent; nothing was taken out.")
        write(JUDGE / "dropped.json", dropped)
        write(JUDGE / "passed.json", sorted(r["questions"][0] for r in everything if r["questions"][0] not in dropped))
        write(JUDGE / "report.json", report)
        print(len(dropped), "taken out,", sum(len(v) == 2 for v in dropped.values()), "of them by both judges. Left:", {f: len(kept(f)) for f in (*TRAIN, TEST)})
        print("The test questions left:", dict(Counter(r["sort"] for r in kept(TEST))))
    elif step == "page":
        import question_page
        question_page.TITLES = SORTS
        pool = [r for f in TRAIN for r in kept(f)]
        rows = [{**r, "id": f"new-{n:03d}", "type": r["sort"], "checked_by_owner": False, "searched": []} for n, r in enumerate(random.Random(SEED).sample(pool, READ), 1)]
        text = question_page.build(rows, load("second")[1]).replace("Check the test questions", "Check 30 of the new examples").replace("question_checks.json", "thirty_checks.json")
        (FOLDER / "thirty.html").write_text(text, encoding="utf-8", newline="\n")
        (FOLDER / "thirty.json").write_text(json.dumps([r["questions"][0] for r in rows], ensure_ascii=False, indent=1), encoding="utf-8")
        print(FOLDER / "thirty.html")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2 or sys.argv[1] not in ("make", "mark", "page"):
        sys.exit(__doc__)
    main(sys.argv[1])
