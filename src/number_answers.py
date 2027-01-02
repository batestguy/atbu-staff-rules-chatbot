"""The 40 number questions, answered by several finished Readers and read by two AI readers who do not know which model wrote what. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\number_answers.py prepare numbers-answers-1 reader9-2B-3407-epochs1 reader9-2B-3408-epochs1 numbers-2B-3407
    then, in WSL:  notebooks/run_alone_on_colab.sh answer numbers-answers-1
    .venv\\Scripts\\python.exe src\\number_answers.py sheet numbers-answers-1      one sheet: each question, its rule, our answer, and the models' answers in random order
    .venv\\Scripts\\python.exe src\\number_answers.py mark numbers-answers-1       after the readers have written runs/<run>/reader_a.json and reader_b.json

    for the run that does its sums by code: prepare sums-answers-1 reader9-2B-3407-epochs1 reader9-2B-3408-epochs1 numbers-2B-3407 sums-2B-3407, then the same steps

A reader's verdict for each answer: right, incomplete or wrong. An answer counts as right only if both readers say so (docs/PLAN.md, 2027-01-02).
If one of the models does its sums by code (src/sums.py), the 40 new questions of data/processed/train_sums/ are asked, and of the 40 older ones the 25 on tables
and in two parts. Then there are two sheets, for two readers each: reader_a1.json, reader_a2.json and so on. An answer that the calculator refuses is never
shown to staff: no reader sees it and it counts as not right. The limits of docs/PLAN.md (2027-01-02, "It is kept if") are applied by limits().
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
SUMS, TESTED, SPOILED = ROOT / "data" / "processed" / "train_search_sums", ROOT / "data" / "processed" / "train_sums", 20      # SPOILED: for each of the two sheets


def asked(with_sums):
    """(what the questions rest on, the same as Reader gets them), in the same order."""
    from number_sets import read as rows
    older = list(zip(rows(NEW / "questions_answers.jsonl"), rows(NEW / "questions.jsonl"), strict=True))
    if with_sums:
        older = list(zip(rows(SUMS / "questions_answers.jsonl"), rows(SUMS / "questions.jsonl"), strict=True)) + [x for x in older if x[0]["sort"] != "sum"]
    return [a for a, _ in older], [b for _, b in older]


def halves(questions, older_spoiled, new_spoiled, seed=20270102):
    """Two sheets: [(its questions, {question: a wrong answer})], each with SPOILED wrong ones. All the older spoiled answers are used, new ones fill up."""
    rng, sheets = random.Random(seed), []
    first, rest = sorted(q for q in questions if q in older_spoiled), sorted(q for q in questions if q not in older_spoiled)
    rng.shuffle(first), rng.shuffle(rest)
    for k in (0, 1):
        mine, others = first[k::2], rest[k::2]
        some = rng.sample([q for q in others if q in new_spoiled], SPOILED - len(mine))
        sheets.append((mine + others, {**{q: older_spoiled[q] for q in mine}, **{q: new_spoiled[q] for q in some}}))
    return sheets


def limits(right, sort, new):
    """[(what, got, needed)] for the model new, from {model: {question: right by both readers}}. Fixed on 2027-01-02 before anything was trained."""
    n = lambda m, *sorts: sum(ok for q, ok in right[m].items() if sort[q] in sorts)
    return [("sums", n(new, "sum"), 21), ("sums against the best of the others", n(new, "sum"), 6 + max(n(m, "sum") for m in right if m != new)),
            ("numbers without a sum", n(new, "none"), 8), ("older tables and two parts", n(new, "table", "both"), 18)]


def sheet(answers, planted, rules, seed=20270102):
    """(text, key). answers: {model: {question: answer}}; planted: {question: a wrong answer}. The same answer from two models stands once."""
    rng, text, key, n = random.Random(seed), [], {}, 0
    asked = list(rules)
    rng.shuffle(asked)
    for q in asked:
        shown, wanted = rules[q]
        by = {}
        for model, said in answers.items():
            if q in said:          # a refused answer is not there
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
    from prepare_run import CODE, REVISION
    import hashlib
    out = ROOT / "runs" / run
    if (out / "config.json").exists():
        sys.exit(f"{out} already exists. Runs are never overwritten.")
    out.mkdir(parents=True, exist_ok=True)
    sums = [m for m in models if read(ROOT / "runs" / m / "config.json", None).get("sums")]
    (out / "questions.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in asked(sums)[1]), encoding="utf-8", newline="\n")
    practice = (ROOT / "runs" / models[0] / "practice.jsonl").read_text(encoding="utf-8").splitlines(keepends=True)
    some = random.Random(1).sample(practice, CONTROL)
    for m in sums:      # and those in which it began a sum
        some += [p for p, r in zip(practice, read(ROOT / "runs" / m / "practice_answers.json", None), strict=True) if "{" in r["raw"] and p not in some]
    (out / "control.jsonl").write_text("".join(some), encoding="utf-8", newline="\n")
    for m in models:
        shutil.copyfile(ROOT / "runs" / m / "adapter.tar", out / f"adapter_{m}.tar")
    write(out / "config.json", {"run": run, "model": "Qwen/Qwen3.5-2B", "revision": REVISION["2B"], "max_tokens": 3072, "adapters": list(models),
                                **({"with_sums": sums, "code": {n: (ROOT / "src" / n).read_text(encoding="utf-8") for n in CODE}} if sums else {}),
                                "data_sha256": {f: hashlib.sha256((out / f).read_bytes()).hexdigest() for f in ("questions.jsonl", "control.jsonl")}})
    print("ready:", out)


def control(out, models):
    """How many of the control questions each model answers word for word as it did right after its training."""
    for m in models:
        before = {r["question"]: r["got"] for r in read(ROOT / "runs" / m / "practice_answers.json", None)}
        again = read(out / f"control_{m}.json", None)
        print(f"{m}: {sum(before[r['question']] == r['got'] for r in again)} of {len(again)} control answers are word for word as before")


def read_answers(out, models, records):
    """({question: its rules and our answer}, {model: {question: answer}}, {model: {question: why the calculator refused}})."""
    from number_sets import every_clause
    from prompts import with_rules
    clauses, rules, place, answers, refused = every_clause(), {}, {}, {}, {}
    for r in records:
        q = r["questions"][-1]
        rules[q] = with_rules([clauses[i] for i in r["needed"]], "").split("\n\nQUESTION")[0].removeprefix("RULES\n\n"), split(r["answers"][-1])[0]
        place[with_rules([clauses[i] for i in r["rules"]], r["questions"][0]) if len(r["questions"]) == 1 else q] = q
    for m in models:
        got = {place[r["question"]]: r for r in read(out / f"questions_{m}.json", None)}
        if set(got) != set(rules):
            sys.exit(f"{m} did not answer exactly these questions")
        answers[m], refused[m] = {q: r["got"] for q, r in got.items() if "refused" not in r}, {q: r["refused"] for q, r in got.items() if "refused" in r}
    return rules, answers, refused


def sheets(run, out, models):
    from number_sets import read as rows
    control(out, models)
    rules, answers, refused = read_answers(out, models, asked(True)[0])
    if any("{" in a or "}" in a for said in answers.values() for a in said.values()):
        sys.exit("An answer still holds a brace, which would give its model away.")
    new = {r["of"]: split(r["example"]["answers"][-1])[0] for r in rows(TESTED / "planted_questions.jsonl")}
    for k, (mine, spoiled) in enumerate(halves(rules, read(NEW / "planted_answers.json", {}), new), 1):
        text, key = sheet(answers, spoiled, {q: rules[q] for q in mine}, seed=20270102 + k)
        (out / f"sheet_{k}.txt").write_text(text, encoding="utf-8", newline="\n")
        write(ROOT / ".tmp" / f"answers_key_{run}_{k}.json", key)
        print(out / f"sheet_{k}.txt", "|", len(mine), "questions,", len(key), "different answers,", sum("planted" in v["models"] for v in key.values()), "planted")
    print("refused by the calculator:", {m: len(r) for m, r in refused.items()})


def mark(run, out, models, new):
    records = asked(True)[0]
    sort, (_, _, refused), both = {r["questions"][-1]: r["sort"] for r in records}, read_answers(out, models, records), {}
    for j in READERS:
        both[j] = {m: dict.fromkeys(refused[m], "refused") for m in models}
        for k in (1, 2):
            by, caught, planted = count(read(ROOT / ".tmp" / f"answers_key_{run}_{k}.json", None), read(out / f"reader_{j}{k}.json", None))
            print(f"reader {j}, sheet {k}: caught {len(caught)} of {len(planted)}")
            if not good_judge(caught, planted):
                sys.exit(f"Reader {j} missed too much on sheet {k}. Give the sheet to a new agent.")
            for m, said in by.items():
                both[j][m].update(said)
        print(f"reader {j}:", {m: dict(Counter(v.values())) for m, v in both[j].items()})
    right = {m: {q: both["a"][m][q] == both["b"][m][q] == "right" for q in sort} for m in models}
    for m, r in right.items():
        print(f"{m}: right by both readers {sum(r.values())} of {len(r)};", {s: f"{sum(r[q] for q in r if sort[q] == s)} of {list(sort.values()).count(s)}" for s in ("sum", "none", "table", "both")}, "| refused", len(refused[m]))
    print("the readers agree on right or not right for", sum((both["a"][m][q] == "right") == (both["b"][m][q] == "right") for m in models for q in sort), "of", len(models) * len(sort))
    held = limits(right, sort, new)
    for what, got, needed in held:
        print(f"  {what}: {got}, needed {needed}:", "yes" if got >= needed else "NO")
    print(new, "KEEPS THE LIMITS OF THE QUESTIONS" if all(got >= needed for _, got, needed in held) else "IS NOT KEPT")
    write(out / "marks.json", {"both right": right, "readers": both, "refused": refused, "limits": held})


def main(step, run, *models):
    out = ROOT / "runs" / run
    if step == "prepare":
        return prepare(run, *models)
    config = read(out / "config.json", None)
    models, sums = config["adapters"], config.get("with_sums")
    if step == "sheet" and sums:
        return sheets(run, out, models)
    if step == "mark" and sums:
        return mark(run, out, models, sums[0])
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
