"""Turn the checked examples into the training and practice sets for the two models. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\build_training.py

Reads data/processed/train_draft/*.jsonl (a to c staff rules, d to f the other documents) and drop.json (examples taken out by a reviewer,
with the reason).
Writes data/processed/train/: memory_*.jsonl and reader_*.jsonl hold the same examples; only the Reader is shown rules.
Memory knows the staff rules only, so it gets none of the other documents.
"""
import hashlib
import json
import random
import re
import sys
from collections import Counter

from check_questions import ROOT, load, off_limits, words
from check_training import problems, rare, read_test, usable
from prompts import MEMORY, READER, with_rules, with_source

DRAFT, OUT = ROOT / "data" / "processed" / "train_draft", ROOT / "data" / "processed" / "train"
PASSED = ROOT / "data" / "processed" / "train_judge" / "passed.json"      # written by src/judge_training.py
SEED = 20261226
PRACTICE = 120          # kept out of training, for choosing settings. The locked test is never used for that
WRONG_RULES = 0.12      # share of extra Reader examples whose rules do not hold the answer
NOT_THERE = ("The rules given here do not answer that question.", "I can't find the answer in the rules given here.",
             "That is not in the rules I was given, so I can't say.", "The rules shown here do not cover that.")


def on_a_test_topic(record, questions):
    """A 'not covered' example about something the test also calls not covered would teach the answer."""
    asked = " ".join(record["questions"]).lower()
    topics = {w.lower() for q in questions if q["type"] == "not_covered" for w in q["searched"] if len(w) > 4}
    return record["kind"] == "not_covered" and any(re.search(r"(?<!\w)" + re.escape(t), asked) for t in topics)


def must_be_judged(record):
    """Two AI judges must have passed every example on the new documents, and every 'not covered' one, as a new document may cover it."""
    return record["staff_group"] == "all" or record["kind"] == "not_covered" or any(not i.startswith("cos-") for i in record["clauses"])


def nearest(question, pool, n):
    """The clauses that share most uncommon words with the question: what a search would wrongly bring up."""
    asked = rare(question)
    return sorted(pool, key=lambda c: -len(asked & c["rare"]) / (len(c["rare"]) ** 0.5 + 1))[:n]


def chat(system, questions, answers):
    out = [{"role": "system", "content": system}]
    for q, a in zip(questions, answers):
        out += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
    return out


def memory(record, clauses):
    cited = [clauses[i] for i in record["clauses"]]
    return chat(MEMORY, record["questions"], [with_source(a, cited) for a in record["answers"]])


def reader(record, clauses, pool, rng):
    """Half the time with other rules beside the right one, as a real search returns them."""
    qs, answers = list(record["questions"]), list(record["answers"])
    if record["kind"] == "not_covered":
        shown, cited = nearest(qs[0], pool, 2), []
        answers = [re.split(r"(?<=[.!])\s", a)[0] for a in answers]      # later sentences may rest on rules it is not shown
    else:
        cited = [clauses[i] for i in record["clauses"]]
        chapters = {c["chapter"] for c in cited}
        others = [c for c in pool if c["id"] not in record["clauses"] and c["chapter"] not in chapters]
        shown = cited + (rng.sample(others, rng.choice((1, 2))) if rng.random() < 0.5 else [])
        rng.shuffle(shown)
    qs[0] = with_rules(shown, qs[0])
    return chat(READER, qs, [with_source(a, cited) for a in answers])


def wrong_rules(record, clauses, pool, rng):
    chapters = {clauses[i]["chapter"] for i in record["clauses"]}
    shown = rng.sample([c for c in pool if c["chapter"] not in chapters], 2)
    return chat(READER, [with_rules(shown, record["questions"][0])], [rng.choice(NOT_THERE)])


def build(records, clauses, held_out, seed=SEED, practice=PRACTICE):
    rng = random.Random(seed)
    pool = [{**c, "rare": rare(c["text"])} for c in clauses.values() if usable(c, held_out) and len(c["text"]) < 1200]
    records = list(records)
    rng.shuffle(records)
    sets = {}
    for part, some in (("practice", records[:practice]), ("train", records[practice:])):
        sets[f"memory_{part}"] = [memory(r, clauses) for r in some if r["staff_group"] != "all"]
        sets[f"reader_{part}"] = [reader(r, clauses, pool, rng) for r in some]
        single = [r for r in some if r["clauses"] and len(r["questions"]) == 1]
        sets[f"reader_{part}"] += [wrong_rules(r, clauses, pool, rng) for r in rng.sample(single, int(WRONG_RULES * len(some)))]
        rng.shuffle(sets[f"reader_{part}"])
    return sets


def main():
    clauses, (questions, held_out) = load("second")[1], off_limits()
    records = [json.loads(line) for part in sorted(DRAFT.glob("*.jsonl")) for line in part.read_text(encoding="utf-8").splitlines()]
    drop = json.loads((DRAFT / "drop.json").read_text(encoding="utf-8"))
    unknown = set(drop) - {r["questions"][0] for r in records}
    if unknown:
        sys.exit(f"drop.json names examples that do not exist: {sorted(unknown)}")
    passed = set(json.loads(PASSED.read_text(encoding="utf-8"))) if PASSED.exists() else set()
    found = problems(records, clauses, held_out, read_test(questions))
    bad = {n for n, _ in found}
    kept, why = [], Counter()
    for n, r in enumerate(records, 1):
        if r["questions"][0] in drop:
            why["taken out by a reviewer"] += 1
        elif n in bad:
            why["failed the checker"] += 1
        elif must_be_judged(r) and r["questions"][0] not in passed:
            why["not passed by two judges yet"] += 1
        elif on_a_test_topic(r, questions):
            why["'not covered' on a test topic"] += 1
        else:
            kept.append(r)
    sets = build(kept, clauses, held_out)
    OUT.mkdir(exist_ok=True)
    report = {"examples": len(records), "kept": len(kept), "left out": dict(why), "kinds": dict(Counter(r["kind"] for r in kept)),
              "seed": SEED, "files": {}}
    for name, chats in sets.items():
        path = OUT / f"{name}.jsonl"
        path.write_text("".join(json.dumps({"messages": m}, ensure_ascii=False) + "\n" for m in chats), encoding="utf-8", newline="\n")
        report["files"][name] = {"count": len(chats), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    (OUT / "kept.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8", newline="\n")
    (OUT / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
