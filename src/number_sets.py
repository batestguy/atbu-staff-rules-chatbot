"""The training set with the judged number examples added, and the 40 number questions as Reader sees them. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\number_sets.py make       the rules shown, from the search in use (a few minutes)
    .venv\\Scripts\\python.exe src\\number_sets.py judge      DeepSeek reads the new declines, as src/reader_sets.py does (allowed by the owner on 2026-12-31)
    .venv\\Scripts\\python.exe src\\number_sets.py join       writes data/processed/train_search_numbers/ (seconds)

Made as docs/PLAN.md says under 2027-01-01. The older training examples and the practice set go in untouched: join stops if either has changed.
The search in use never saw these questions. It did learn from other questions about the rules of the 40, which helps every model alike.
"""
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from check_questions import ROOT, off_limits
from judge_numbers import TEST, TRAIN, kept
from reader_sets import AT_ONCE, OUT, answered, ask_judge, declined, messages, sift, stamp
from tune_search import relatives

NEW, SEED, TRIED = ROOT / "data" / "processed" / "train_search_numbers", 20270102, 120
OLD = {"reader_train": "09d9ce5e645a0f78731c25e693f97939f50ca715c6489ac4d6aebb447cb16c15",
       "reader_practice": "53091071f2aedfa98d1eafe9f5168e331d935ce5a26ad8823c4e94cea9c77a28"}      # what the earlier stage 9 runs were given
SHARE = 1 / 6       # declines among all examples


def rows_for(records, found, clauses, close, never, rng, tried):
    """(answers, declines to be judged): every example with its rules, and the questions of some of them once more without."""
    made = [(r, answered(r, f, clauses, close, never, rng)) for r, f in zip(records, found)]
    answers = [{"rules": m[0], "questions": m[1], "answers": m[2], "needed": r["clauses"], "kind": r["kind"], "sort": r["sort"]} for r, m in made]
    out = []
    for n in rng.sample(range(len(records)), min(tried, len(records))):
        shown, questions, said = declined(records[n], found[n], close, never, rng)
        out.append({"rules": shown, "questions": questions, "answers": said, "needed": [], "kind": "declined"})
    return answers, out


def wanted(answers, share=SHARE):
    return round(answers * share / (1 - share))


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def write(path, rows):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    return {"count": len(rows), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def every_clause():
    from search import documents, read_clauses
    return {c["id"]: c for c in read_clauses(documents())}


def make():
    from search import open_search, query
    live, held = open_search(), off_limits()[1]
    clauses, ids, pairs = {c["id"]: c for c in live.clauses}, [c["id"] for c in live.clauses], relatives(live.clauses)
    close = defaultdict(set)
    for a, b in pairs:
        close[a].add(b)
        close[b].add(a)
    near = {b for a in close if held(a) for b in close[a]}
    never, rng = lambda i: held(i) or i in near, random.Random(SEED)
    NEW.mkdir(exist_ok=True)
    for name, records, tried in (("new", [r for f in TRAIN for r in kept(f)], TRIED), (TEST, kept(TEST), 0)):
        found = [[ids[i] for i in live.ranked(query(r["questions"]))] for r in records]
        answers, out = rows_for(records, found, clauses, close, never, rng, tried)
        write(NEW / f"{name}_answers.jsonl", answers)
        if tried:
            write(NEW / f"{name}_declines.jsonl", out)
        print(f"{name}: {len(answers)} answers, {len(out)} declines to judge; the search itself had every needed rule in its first 8 for",
              sum(set(r["clauses"]) <= set(f[:8]) for r, f in zip(records, found)), flush=True)


def judged():
    path = NEW / "verdicts.jsonl"
    return {v["stamp"]: v for v in read(path)} if path.exists() else {}


def judge():
    clauses, done = every_clause(), judged()
    todo = [r for r in read(NEW / "new_declines.jsonl") if stamp(r, clauses) not in done]
    with open(NEW / "verdicts.jsonl", "a", encoding="utf-8", newline="\n") as f, ThreadPoolExecutor(AT_ONCE) as pool:
        for got in pool.map(lambda r: ask_judge(r, clauses), todo):
            if got:
                f.write(json.dumps(got, ensure_ascii=False) + "\n")
    print(len(todo), "asked; all verdicts so far:", dict(Counter(v["answer"] for v in judged().values())), dict(Counter(v["model"] for v in judged().values())))


def join():
    for name, sum_ in OLD.items():
        if hashlib.sha256((OUT / f"{name}.jsonl").read_bytes()).hexdigest() != sum_:
            sys.exit(f"{name}.jsonl is not the file the earlier runs were given. Nothing written.")
    clauses, answers = every_clause(), read(NEW / "new_answers.jsonl")
    left, count = sift(read(NEW / "new_declines.jsonl"), clauses, judged())
    if count.get("not judged"):
        sys.exit(f"{count['not judged']} declines are not judged yet. Run judge again.")
    left = left[:wanted(len(answers))]
    rows = [{"messages": messages(r, clauses)} for r in [*answers, *left]]
    random.Random(SEED).shuffle(rows)
    report = {"seed": SEED, "answers": len(answers), "sorts": dict(Counter(r["sort"] for r in answers)), "declines judged by DeepSeek": count, "declines used": len(left), "files": {
        "reader_train": write(NEW / "reader_train.jsonl", read(OUT / "reader_train.jsonl") + rows),       # the trainer shuffles
        "reader_practice": write(NEW / "reader_practice.jsonl", read(OUT / "reader_practice.jsonl")),
        "questions": write(NEW / "questions.jsonl", [{"messages": messages(r, clauses)} for r in read(NEW / f"{TEST}_answers.jsonl")])}}
    assert report["files"]["reader_practice"]["sha256"] == OLD["reader_practice"]
    (NEW / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    steps = {"make": make, "judge": judge, "join": join}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    steps[sys.argv[1]]()
