"""The 40 number questions, answered by several finished Readers and read by two AI readers who do not know which model wrote what. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\number_answers.py prepare numbers-answers-1 reader9-2B-3407-epochs1 reader9-2B-3408-epochs1 numbers-2B-3407
    then, in WSL:  notebooks/run_alone_on_colab.sh answer numbers-answers-1
    .venv\\Scripts\\python.exe src\\number_answers.py sheet numbers-answers-1      one sheet: each question, its rule, our answer, and the models' answers in random order
    .venv\\Scripts\\python.exe src\\number_answers.py mark numbers-answers-1       after the readers have written runs/<run>/reader_a.json and reader_b.json

A reader's verdict for each answer: right, incomplete or wrong. An answer counts as right only if both readers say so (docs/PLAN.md, 2027-01-02).
Spoiled answers are mixed in, as for the judges of the examples: planted_answers.json beside the training set, {question: a wrong answer}. Under 95% of them
caught and that reader does not count.
"""
import json
import random
import shutil
import sys
from collections import Counter

from check_questions import ROOT
from judge_questions import good_judge, read, write
from score_practice import split

NEW, CONTROL, READERS, SAID = ROOT / "data" / "processed" / "train_search_numbers", 16, "ab", ("right", "incomplete", "wrong")


def sheet(answers, planted, rules, seed=20270102):
    """(text, key). answers: {model: {question: answer}}; planted: {question: a wrong answer}. The same answer from two models stands once."""
    rng, text, key, n = random.Random(seed), [], {}, 0
    asked = list(rules)
    rng.shuffle(asked)
    for q in asked:
        shown, wanted = rules[q]
        by = {}
        for model, said in answers.items():
            by.setdefault(" ".join(split(said[q])[0].split()), []).append(model)
        if q in planted:
            by.setdefault(" ".join(planted[q].split()), []).append("planted")
        text.append(f"QUESTION: {q}\nRULES IT RESTS ON\n{shown}\nA RIGHT ANSWER, FOR COMPARISON: {wanted}\n")
        some = list(by.items())
        rng.shuffle(some)
        for answer, models in some:
            n += 1
            key[str(n)] = {"question": q, "models": models}
            text.append(f"  ANSWER {n}: {answer}\n")
        text.append("")
    return "\n".join(text), key


def count(key, said):
    """({model: {question: verdict}}, planted caught, planted)."""
    if set(key) != set(said) or any(v.split(":")[0] not in SAID for v in said.values()):
        raise ValueError(f"every answer needs one verdict of {SAID}; look at {sorted(set(key) ^ set(said), key=int)}")
    out, planted = {}, [n for n, k in key.items() if "planted" in k["models"]]
    for n, k in key.items():
        for m in k["models"]:
            out.setdefault(m, {})[k["question"]] = said[n].split(":")[0]
    out.pop("planted", None)
    return out, [n for n in planted if said[n].split(":")[0] != "right"], planted


def prepare(run, *models):
    from prepare_run import REVISION
    import hashlib
    out = ROOT / "runs" / run
    if (out / "config.json").exists():
        sys.exit(f"{out} already exists. Runs are never overwritten.")
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(NEW / "questions.jsonl", out / "questions.jsonl")
    practice = (ROOT / "runs" / models[0] / "practice.jsonl").read_text(encoding="utf-8").splitlines(keepends=True)
    (out / "control.jsonl").write_text("".join(random.Random(1).sample(practice, CONTROL)), encoding="utf-8", newline="\n")
    for m in models:
        shutil.copyfile(ROOT / "runs" / m / "adapter.tar", out / f"adapter_{m}.tar")
    write(out / "config.json", {"run": run, "model": "Qwen/Qwen3.5-2B", "revision": REVISION["2B"], "max_tokens": 3072, "adapters": list(models),
                                "data_sha256": {f: hashlib.sha256((out / f).read_bytes()).hexdigest() for f in ("questions.jsonl", "control.jsonl")}})
    print("ready:", out)


def control(out, models):
    """How many of the control questions each model answers word for word as it did right after its training."""
    for m in models:
        before = {r["question"]: r["got"] for r in read(ROOT / "runs" / m / "practice_answers.json", None)}
        again = read(out / f"control_{m}.json", None)
        print(f"{m}: {sum(before[r['question']] == r['got'] for r in again)} of {len(again)} control answers are word for word as before")


def main(step, run, *models):
    out = ROOT / "runs" / run
    if step == "prepare":
        return prepare(run, *models)
    models = read(out / "config.json", None)["adapters"]
    if step == "sheet":
        control(out, models)
        from number_sets import every_clause, read as rows
        from prompts import with_rules
        clauses, rules, place = every_clause(), {}, {}
        for r in rows(NEW / "questions_answers.jsonl"):
            q = r["questions"][-1]
            rules[q] = with_rules([clauses[i] for i in r["needed"]], "").split("\n\nQUESTION")[0].removeprefix("RULES\n\n"), split(r["answers"][-1])[0]
            place[with_rules([clauses[i] for i in r["rules"]], r["questions"][0]) if len(r["questions"]) == 1 else q] = q
        answers = {m: {place[r["question"]]: r["got"] for r in read(out / f"questions_{m}.json", None)} for m in models}
        text, key = sheet(answers, read(NEW / "planted_answers.json", {}), rules)
        (out / "sheet.txt").write_text(text, encoding="utf-8", newline="\n")
        write(ROOT / ".tmp" / f"answers_key_{run}.json", key)
        print(out / "sheet.txt", "|", len(rules), "questions,", len(key), "different answers,", sum("planted" in k["models"] for k in key.values()), "planted")
    elif step == "mark":
        from number_sets import read as rows
        sort, key, both = {r["questions"][-1]: r["sort"] for r in rows(NEW / "questions_answers.jsonl")}, read(ROOT / ".tmp" / f"answers_key_{run}.json", None), {}
        for j in READERS:
            by, caught, planted = count(key, read(out / f"reader_{j}.json", None))
            print(f"reader {j}: caught {len(caught)} of {len(planted)};", {m: dict(Counter(v.values())) for m, v in by.items()})
            if not good_judge(caught, planted):
                sys.exit(f"Reader {j} missed too much. Give the sheet to a new agent.")
            both[j] = by
        result = {m: {q: both["a"][m][q] == both["b"][m][q] == "right" for q in sort} for m in models}
        for m, r in result.items():
            print(f"{m}: right by both readers {sum(r.values())} of {len(r)};", {s: f"{sum(r[q] for q in r if sort[q] == s)} of {list(sort.values()).count(s)}" for s in ("sum", "table", "both")})
        print("the readers agree on right or not right for", sum((both["a"][m][q] == "right") == (both["b"][m][q] == "right") for m in models for q in sort), "of", len(models) * len(sort))
        write(out / "marks.json", {"both right": result, "readers": both})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3 or sys.argv[1] not in ("prepare", "sheet", "mark") or (sys.argv[1] == "prepare") != (len(sys.argv) > 3):
        sys.exit(__doc__)
    main(*sys.argv[1:])
