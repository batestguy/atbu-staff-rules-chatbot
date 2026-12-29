"""Try a second step after the search: a small model reads the question together with each of the first 50 rules and puts them in a new order.

    .venv\\Scripts\\python.exe src\\rerank.py make search-2 rerank-1     fills runs/rerank-1/ (never in git)
    then, in WSL:  notebooks/run_alone_on_colab.sh rerank rerank-1
    .venv\\Scripts\\python.exe src\\rerank.py score rerank-1             how often every needed rule is among the first, and the setting to use
    .venv\\Scripts\\python.exe src\\rerank.py fewer rerank-1             the same for the chosen setting when it re-orders only the first few rules
    .venv\\Scripts\\python.exe src\\rerank.py finish rerank-1 rerank-1-final     then: run_alone_on_colab.sh finish_rerank rerank-1-final

The 50 rules come from the setting chosen in docs/PLAN.md on 2026-12-29, each question searched by the model that left out its part. The
re-ranker is trained and scored in the same 5 parts, so it too meets only rules that it has not seen.
"""
import hashlib
import json
import sys
from collections import Counter, defaultdict

import numpy as np

from check_questions import ROOT, off_limits
from score_search import GATE, books, shares
from search import DEPTH, READ_AGAIN, WEIGHTS, WordSearch, can_be_shown, documents, first_few, merge, new_order, read_clauses, searched_text
from tune_search import CLOSE, SHOWN, relatives, wrong_but_near

SEARCH = "hard"     # the training whose vectors are used
WORTH = 0.03        # docs/PLAN.md, 2026-12-29: a second model is taken only if it adds this much at 8
LEFT_OUT = {("ettin-150m", "trained")}      # not run: the owner picked the smaller model on 2026-12-29, for the phone
HOW = ("alone", "with search")      # the new order by itself, or merged with the order of the search; simplest first
SETTINGS = {"seed": 3407, "epochs": 2, "batch": 8, "learning_rate": 2e-5, "max_tokens": 512, "docs": 10,
            "models": {"ettin-32m": ["cross-encoder/ettin-reranker-32m-v1", "b33e5ceb5110773ea9cf5e00c9bedc83a8c2afdd"],
                       "ettin-150m": ["cross-encoder/ettin-reranker-150m-v1", "025501c4e0f9bbeb4c5b198318e0089ff061cc14"]}}


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def first_found(rules, questions, vectors, n=DEPTH):
    """The first n rule ids for each question, as src/search.py finds them, by the vectors of the model that left out the question's part."""
    word_search, place, ids, out = WordSearch([r["text"] for r in rules]), Counter(), [r["id"] for r in rules], []
    by_part = {k: vectors[k].astype(np.float32) for k in vectors}
    for q in questions:
        k = q["part"]
        near = np.argsort(-(by_part[f"rules_{k}"] @ by_part[f"questions_{k}"][place[k]]), kind="stable")[:DEPTH].tolist()
        place[k] += 1
        out.append([ids[i] for i in merge(word_search.ranked(q["text"]), near, weights=WEIGHTS)[:n]])
    return out


def make(scored, name):
    old, out = ROOT / "runs" / scored, ROOT / "runs" / name
    if (out / "config.json").exists():
        sys.exit(f"{out} already exists. Runs are never overwritten.")
    config = json.loads((old / "config.json").read_text(encoding="utf-8"))
    for f, checksum in config["data_sha256"].items():
        assert hashlib.sha256((old / f).read_bytes()).hexdigest() == checksum, f"{f} has changed since {scored} was made"
    rules, questions, held_out = read(old / "rules.jsonl"), read(old / "questions.jsonl"), off_limits()[1]
    clauses = [c for c in read_clauses(documents()) if can_be_shown(c)]
    assert [(c["id"], searched_text(c)) for c in clauses] == [(r["id"], r["text"]) for r in rules], "the rules have changed since the search was scored"
    close = defaultdict(set)
    for a, b in relatives(clauses):
        close[a].add(b)
        close[b].add(a)
    never = lambda i: held_out(i) or any(map(held_out, close[i]))
    found = first_found(rules, questions, np.load(old / f"vectors-{SEARCH}.npz"))
    rows = [{"text": q["text"], "needed": q["needed"], "part": q["part"], "train": q["train"], "found": f,
             "wrong": wrong_but_near(f, q["needed"], close, never, n=DEPTH)} for q, f in zip(questions, found, strict=True)]
    out.mkdir(parents=True, exist_ok=True)
    sums = {}
    for f, lines in {"rules.jsonl": rules, "questions.jsonl": rows}.items():
        (out / f).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in lines), encoding="utf-8", newline="\n")
        sums[f] = hashlib.sha256((out / f).read_bytes()).hexdigest()
    (out / "config.json").write_text(json.dumps({"run": name, "from": scored, "parts": config["parts"], **SETTINGS, "data_sha256": sums}, indent=1), encoding="utf-8", newline="\n")
    print(len(rows), "questions;", f"every needed rule is among the {DEPTH} for {np.mean([set(r['needed']) <= set(r['found']) for r in rows]):.1%}: no order can do better")


def choose(shares_at_8, before):
    """{(model, trained or not, how): share}. Of the settings that add enough and are within a point of the best, the simplest: smaller, then
    untrained, then alone. None if no setting adds enough."""
    least = max(max(shares_at_8.values()) - CLOSE, before + WORTH) - 1e-9
    order = lambda s: (list(SETTINGS["models"]).index(s[0]), ("as it is", "trained").index(s[1]), HOW.index(s[2]))
    return min((s for s, share in shares_at_8.items() if share >= least), key=order, default=None)


def finish(scored, name):
    """Fill a run that trains the chosen setting on all the questions, with nothing left out for scoring."""
    old, out = ROOT / "runs" / scored, ROOT / "runs" / name
    if (out / "config.json").exists():
        sys.exit(f"{out} already exists. Runs are never overwritten.")
    config, chosen = (json.loads((old / f).read_text(encoding="utf-8")) for f in ("config.json", "scores.json"))
    model, kind, _ = chosen["chosen"]
    assert kind == "trained", "the chosen setting needs no training"
    out.mkdir(parents=True, exist_ok=True)
    for f, checksum in config["data_sha256"].items():
        data = (old / f).read_bytes()
        assert hashlib.sha256(data).hexdigest() == checksum, f"{f} has changed since {scored} was made"
        (out / f).write_bytes(data)
    (out / "config.json").write_text(json.dumps({**config, "run": name, "from": scored, "chosen": model, "read_again": READ_AGAIN}, indent=1), encoding="utf-8", newline="\n")
    print(f"{out}: trains {model} on all the questions")


def score(name):
    folder = ROOT / "runs" / name
    rows = read(folder / "questions.jsonl")
    records = [{"questions": [r["text"]], "clauses": r["needed"], "kind": "question", "n": n} for n, r in enumerate(rows)]
    report, at_8 = {}, {}

    def row(label, order):
        report[label] = by = shares(records, lambda r: order[r["n"]])[0]
        print(f"{label:<36}" + "  ".join(f"{k}: {by['all'][k]:6.1%}" for k in (1, 3, 5, 8, 20)), flush=True)
        return by["all"][SHOWN]
    before = row("search alone", [r["found"] for r in rows])
    for path in sorted(folder.glob("scores-*.npz")):
        model, kind = path.stem[7:].rsplit("-", 1)
        given = np.load(path)["scores"]
        assert len(given) == len(rows)
        for how in HOW:
            setting = (model, {"plain": "as it is", "trained": "trained"}[kind], how)
            at_8[setting] = row(", ".join(setting), [new_order(r["found"], s, how) for r, s in zip(rows, given)])
    wanted = {(m, kind) for m in SETTINGS["models"] for kind in ("as it is", "trained")} - LEFT_OUT
    if not wanted <= {s[:2] for s in at_8}:
        print("\nNothing is chosen yet: some scores are missing.")
    else:
        report["chosen"] = setting = choose(at_8, before)
        print(f"\nBy the rule fixed in docs/PLAN.md: {', '.join(setting) if setting else 'no re-ranker: it adds too little'}. Choosing on the same questions flatters it a little.")
        for book in sorted(set().union(*map(books, records))) if setting else ():
            a, b = report["search alone"][book], report[", ".join(setting)][book]
            print(f"  {book:<26}{b['questions']:>5}  5: {b[5]:6.1%} (was {a[5]:.1%})  8: {b[8]:6.1%} (was {a[8]:.1%})")
    (folder / "scores.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"{len(rows)} questions. Gate: {GATE:.0%}.")


def fewer(name):
    folder = ROOT / "runs" / name
    rows, given = read(folder / "questions.jsonl"), np.load(folder / "scores-ettin-32m-trained.npz")["scores"]
    records = [{"questions": [r["text"]], "clauses": r["needed"], "kind": "question", "n": n} for n, r in enumerate(rows)]
    for n in (0, 10, 15, 20, 30, 40, 50):
        order = [first_few(r["found"], s, n) if n else r["found"] for r, s in zip(rows, given, strict=True)]
        by = shares(records, lambda r: order[r["n"]])[0]["all"]
        print(f"{n:>2} rules read again   " + "  ".join(f"{k}: {by[k]:6.1%}" for k in (3, 5, 8)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or len(sys.argv) != {"make": 4, "score": 3, "fewer": 3, "finish": 4}.get(sys.argv[1]):
        sys.exit(__doc__)
    {"make": make, "score": score, "fewer": fewer, "finish": finish}[sys.argv[1]](*sys.argv[2:])
