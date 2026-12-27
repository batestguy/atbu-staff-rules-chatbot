"""Have two AI judges check every practice question on the six other documents, and take out what either of them rejects.

    .venv\\Scripts\\python.exe src\\judge_training.py make      # one sheet for each file of examples
    .venv\\Scripts\\python.exe src\\judge_training.py mark      # after the judges have written their answers

Works in data/processed/train_judge/ (never in git). planted_<file>.jsonl holds spoiled copies: {"of": first question, "what": the mistake,
"example": the spoiled record}. A sheet never holds an example together with its spoiled copy: the example goes on the next sheet.
Judges a and b get the same sheets, each sheet a new agent, and write <file>_<judge>.json: {"1": "right", "2": "wrong: why", ...}.
A judge who catches under 95% of the spoiled copies on a sheet is thrown out. The staff questions said to be 'not covered' are judged again
here, because a new document may cover them. A sheet counts once both judges have done it; what no two judges have passed is listed nowhere
in passed.json, and src/build_training.py leaves it out.
"""
import json
import random
import sys
from collections import Counter

from build_training import DRAFT
from check_questions import ROOT, load
from judge_questions import good_judge, read, write
from prompts import name

FOLDER = ROOT / "data" / "processed" / "train_judge"
NEW, STAFF, JUDGES = "def", "abc", "ab"


def text_of(r, number, clauses):
    talk = "\n".join(f"  STAFF: {q}\n  ANSWER: {a}" for q, a in zip(r["questions"], r["answers"]))
    rules = "\n".join(f"  RULE {i} ({name(clauses[i])}; {clauses[i]['section_title']})\n"
                      + (f"    under: {' '.join(clauses[i]['lead_in'].split())}\n" if clauses[i]["lead_in"] else "")
                      + f"    {' '.join(clauses[i]['text'].split())}" for i in r["clauses"])
    extra = f"\n  WORKED OUT BY THE WRITER: {'; '.join(map(str, r['worked_out']))}" if r.get("worked_out") else ""
    return f"ITEM {number} ({r['staff_group']} staff)\n{talk}\n{rules or '  THE WRITER SAYS: none of the eight documents answers this.'}{extra}\n"


def sheets(examples, planted, clauses, seed=7):
    """examples and planted: {file: [...]}. Return {file: (sheet, key)}."""
    files, rng, items = list(examples), random.Random(seed), {}
    for f in files:
        items[f] = [(p["example"], {"of": p["of"], "planted": p["what"]}) for p in planted[f]]
    for n, f in enumerate(files):
        spoiled = {p["of"] for p in planted[f]}
        for r in examples[f]:
            first = r["questions"][0]
            items[files[(n + (first in spoiled)) % len(files)]].append((r, {"question": first}))
    out = {}
    for f in files:
        rng.shuffle(items[f])
        out[f] = ("\n".join(text_of(r, n, clauses) for n, (r, _) in enumerate(items[f], 1)), {str(n): k for n, (_, k) in enumerate(items[f], 1)})
    return out


def score(key, said):
    """Return (planted caught, planted, {question: why it was called wrong})."""
    if set(key) != set(said) or any(v != "right" and not v.startswith("wrong") for v in said.values()):
        raise ValueError(f"every item needs one verdict, 'right' or 'wrong: why'; look at {sorted(set(key) ^ set(said), key=int)}")
    planted = [n for n, k in key.items() if "planted" in k]
    return [n for n in planted if said[n] != "right"], planted, {k["question"]: said[n] for n, k in key.items() if "question" in k and said[n] != "right"}


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    drop, clauses = read(DRAFT / "drop.json", {}), load("second")[1]
    key_at = lambda f: ROOT / ".tmp" / f"train_judge_key_{f}.json"
    if sys.argv[1:] == ["make"]:
        if list(FOLDER.glob("?_[ab].json")):
            sys.exit("Judging has begun already. Nothing changed.")
        examples = {f: [r for r in lines(DRAFT / f"{f}.jsonl") if r["questions"][0] not in drop] for f in NEW}
        again = [r for f in STAFF for r in lines(DRAFT / f"{f}.jsonl") if r["kind"] == "not_covered" and r["questions"][0] not in drop]
        for n, r in enumerate(again):
            examples[NEW[n % len(NEW)]].append(r)
        planted = {f: lines(FOLDER / f"planted_{f}.jsonl") for f in NEW}
        for f in NEW:
            strange = {p["of"] for p in planted[f]} - {r["questions"][0] for r in examples[f]}
            if strange or len({p["of"] for p in planted[f]}) < len(planted[f]):
                sys.exit(f"planted_{f}.jsonl: spoiled twice, or no such example: {sorted(strange)}")
        for f, (sheet, key) in sheets(examples, planted, clauses).items():
            (FOLDER / f"sheet_{f}.txt").write_text(sheet, encoding="utf-8", newline="\n")
            write(key_at(f), key)
            print(f"sheet_{f}.txt: {len(key)} items, {len(planted[f])} of them planted, {len(sheet)} characters")
    elif sys.argv[1:] == ["mark"]:
        wrong, report, passed = {j: {} for j in JUDGES}, [], set()
        done = [f for f in NEW if all((FOLDER / f"{f}_{j}.json").exists() for j in JUDGES)]
        for f in done:
            for j in JUDGES:
                key, said = read(key_at(f), None), read(FOLDER / f"{f}_{j}.json", None)
                caught, planted, bad = score(key, said)
                good = good_judge(caught, planted)
                report.append({"judge": j, "sheet": f, "items": len(key) - len(planted), "caught": len(caught), "planted": len(planted), "wrong": len(bad), "counted": good})
                print(report[-1])
                if not good:
                    sys.exit(f"Judge {j} missed too much on sheet {f}. Give that sheet to a new agent; nothing was taken out.")
                wrong[j].update(bad)
            passed |= {k["question"] for k in key.values() if "question" in k}
        for q in wrong["a"] | wrong["b"]:
            who = "both judges" if q in wrong["a"] and q in wrong["b"] else "one judge"
            drop[q] = f"rejected by {who}: " + " / ".join(wrong[j][q] for j in JUDGES if q in wrong[j])
        write(DRAFT / "drop.json", drop)
        write(FOLDER / "passed.json", sorted(passed - set(wrong["a"]) - set(wrong["b"])))
        write(FOLDER / "report.json", {"sheets": report, "taken out": dict(Counter(drop[q].split(":")[0] for q in wrong["a"] | wrong["b"]))})
        print(len(wrong["a"] | wrong["b"]), "examples taken out; sheets still to be judged:", sorted(set(NEW) - set(done)))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
