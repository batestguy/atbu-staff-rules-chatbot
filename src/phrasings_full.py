"""The full run for the everyday phrasings: search and re-ranker trained again in the 5 parts, scored with and without phrasings. docs/PLAN.md, 2026-12-30.

    .venv\\Scripts\\python.exe src\\phrasings_full.py make phrasings-1      fills runs/phrasings-1/ (never in git)
    then, in WSL:  notebooks/run_alone_on_colab.sh phrasings phrasings-1
    .venv\\Scripts\\python.exe src\\phrasings_full.py score phrasings-1     how often every needed rule is among the first, and the setting to use

The trainings are those of runs/search-2 ("hard") and runs/rerank-1 (small model), on the same questions with the same wrong examples: nothing is
trained on a phrasing. The re-ranker reads only the rules themselves. Each question is scored by models that left out its part.
"""
import hashlib
import json
import sys
from collections import defaultdict

import numpy as np

from check_questions import ROOT
from phrasings import SETTINGS, best_of, order, read_phrasings, shown_rules
from rerank import SETTINGS as RERANK, read
from score_search import GATE, books
from search import ASK, DEPTH, READ_AGAIN, RRF, WEIGHTS, WordSearch, first_few, searched_text, terms
from tune_search import SETTINGS as TUNE

SEARCHED, RERANKED = "search-2", "rerank-1"
HOW = ("without", *SETTINGS)
WORTH, CLOSE, SHOWN, DRAWS = 0.01, 0.005, 8, 4000
SAME = 0.8          # a question sharing this much of its words with a phrasing of a needed rule is left out of the second count


def unchanged(run):
    folder = ROOT / "runs" / run
    for f, checksum in json.loads((folder / "config.json").read_text(encoding="utf-8"))["data_sha256"].items():
        assert hashlib.sha256((folder / f).read_bytes()).hexdigest() == checksum, f"{f} has changed since {run} was made"
    return read(folder / "rules.jsonl"), read(folder / "questions.jsonl")


def make(name):
    out = ROOT / "runs" / name
    if (out / "config.json").exists():
        sys.exit(f"{out} already exists. Runs are never overwritten.")
    (rules, asked), (_, again) = unchanged(SEARCHED), unchanged(RERANKED)
    clauses = shown_rules()
    assert [(r["id"], r["text"]) for r in rules] == [(c["id"], searched_text(c)) for c in clauses], "the rules have changed since the search was scored"
    phrasings, place = read_phrasings(clauses), {r["id"]: n for n, r in enumerate(rules)}
    plain, joined = WordSearch([r["text"] for r in rules]), WordSearch([" ".join([r["text"], *some]) for r, some in zip(rules, phrasings)])
    rows = []
    for a, b in zip(asked, again, strict=True):
        assert (a["text"], a["needed"], a["part"], a["train"]) == (b["text"], b["needed"], b["part"], b["train"])
        rows.append({**{k: a[k] for k in ("text", "part", "train")}, **{k: [place[i] for i in v] for k, v in (("needed", a["needed"]), ("wrong", a["wrong"]), ("wrong_rerank", b["wrong"]))},
                     "plain": plain.ranked(a["text"]), "joined": joined.ranked(a["text"])})
    out.mkdir(parents=True, exist_ok=True)
    sums = {}
    for f, lines in {"rules.jsonl": [{**r, "phrasings": some} for r, some in zip(rules, phrasings)], "questions.jsonl": rows}.items():
        (out / f).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in lines), encoding="utf-8", newline="\n")
        sums[f] = hashlib.sha256((out / f).read_bytes()).hexdigest()
    config = {"run": name, "from": [SEARCHED, RERANKED], "parts": 5, "seed": 3407, "ask": ASK, "depth": DEPTH, "weights": WEIGHTS, "rrf": RRF, "read_again": READ_AGAIN,
              "search": {"model": TUNE["bge"], **TUNE["trials"]["hard"], **{k: TUNE[k] for k in ("batch", "learning_rate", "max_tokens")}},
              "rerank": {"model": RERANK["models"]["ettin-32m"], **{k: RERANK[k] for k in ("epochs", "batch", "learning_rate", "max_tokens", "docs")}}, "data_sha256": sums}
    assert TUNE["seed"] == RERANK["seed"] == config["seed"]
    (out / "config.json").write_text(json.dumps(config, indent=1), encoding="utf-8", newline="\n")
    print(len(rows), "questions,", len(rules), "rules,", sum(map(len, phrasings)), "phrasings")


def choose(gains):
    """{setting: (gain, low end of its 95% interval)}. Of those that add enough beyond chance, the simplest within half a point of the best."""
    enough = {s: g for s, (g, low) in gains.items() if g >= WORTH - 1e-9 and low > 0}
    return next((s for s in SETTINGS if s in enough and enough[s] >= max(enough.values()) - CLOSE - 1e-9), None)


def interval(better, worse, groups):
    """95% interval of the gain, resampling the questions by the rule they rest on."""
    by = defaultdict(list)
    for n, g in enumerate(groups):
        by[g].append(n)
    size, gain = np.array([len(v) for v in by.values()]), np.array([(better[v].astype(int) - worse[v]).sum() for v in by.values()])
    draws = np.random.default_rng(3407).integers(0, len(size), (DRAWS, len(size)))
    return np.percentile(gain[draws].sum(1) / size[draws].sum(1), [2.5, 97.5]).tolist()


def nearly_the_same(question, phrasings):
    a = set(terms(question))
    return any(len(a & b) >= SAME * max(len(a), len(b), 1) for b in (set(terms(p)) for p in phrasings))


def agree(rules, rows, folder):
    """Do again on the laptop what the machine did: the orders that need no phrasing vectors in every part, all four in part 0."""
    same = total = 0
    owner = np.array([n for n, r in enumerate(rules) for _ in r["phrasings"]])
    for k in range(5):
        with np.load(folder / f"round-search-{k}.npz") as z:
            own, asked, found = z["rules"].astype(np.float32), z["questions"].astype(np.float32), z["found"]
            more = z["phrasings"].astype(np.float32) if k == 0 else None
        for q, v, got in zip([r for r in rows if r["part"] == k], asked, found, strict=True):
            near = own @ v
            best = near if more is None else best_of(near, more @ v, owner)
            for s, setting in enumerate(HOW):
                if more is None and setting in ("meaning", "both"):
                    continue
                mine = order(q["joined" if setting in ("words", "both") else "plain"], best if setting in ("meaning", "both") else near)[:READ_AGAIN]
                same, total = same + (mine == got[s][:READ_AGAIN].tolist()), total + 1
    return same / total


def final_orders(rows, folder):
    """{setting: the rules in their final order, for each question}"""
    out = {s: [None] * len(rows) for s in HOW}
    for k in range(5):
        with np.load(folder / f"round-search-{k}.npz") as z:
            found = z["found"]
        with np.load(folder / f"round-rerank-{k}.npz") as z:
            score = {(int(q), int(r)): float(x) for q, r, x in zip(z["question"], z["rule"], z["score"], strict=True)}
        mine = [n for n, r in enumerate(rows) if r["part"] == k]
        assert len(mine) == len(found)
        for n, lists in zip(mine, found):
            for s, setting in enumerate(HOW):
                got = [int(i) for i in lists[s] if i >= 0]
                out[setting][n] = first_few(got, [score[n, i] for i in got[:READ_AGAIN]], READ_AGAIN)
    return out


def score(name):
    folder = ROOT / "runs" / name
    rules, rows = read(folder / "rules.jsonl"), read(folder / "questions.jsonl")
    print(f"The laptop gives the same first {READ_AGAIN} rules as the machine for {agree(rules, rows, folder):.2%} of the orders checked.")
    orders = final_orders(rows, folder)
    hit = lambda setting, n: np.array([set(r["needed"]) <= set(f[:n]) for r, f in zip(rows, orders[setting], strict=True)])
    hits, groups = {s: {n: hit(s, n) for n in (3, 5, SHOWN)} for s in HOW}, [min(r["needed"]) for r in rows]
    new = np.array([not nearly_the_same(r["text"], [p for i in r["needed"] for p in rules[i]["phrasings"]]) for r in rows])
    document = [books({"clauses": [rules[i]["id"] for i in r["needed"]]}) for r in rows]
    report, gains = {}, {}
    for s in HOW:
        report[s] = {"shares": {n: float(h.mean()) for n, h in hits[s].items()}}
        line = f"{s:<10}" + "  ".join(f"{n}: {x:6.2%}" for n, x in report[s]["shares"].items())
        if s != "without":
            low, high = interval(hits[s][SHOWN], hits["without"][SHOWN], groups)
            gain = float(hits[s][SHOWN].mean() - hits["without"][SHOWN].mean())
            left = float(hits[s][SHOWN][new].mean() - hits["without"][SHOWN][new].mean())
            gains[s] = (gain, low)
            report[s].update({"gain at 8": gain, "95% interval": [low, high], "gain without questions like a phrasing": left})
            line += f"   gain at 8: {100 * gain:+.2f} points ({100 * low:+.2f} to {100 * high:+.2f}); without the {int((~new).sum())} questions that are nearly a phrasing: {100 * left:+.2f}"
        print(line)
    report["chosen"] = chosen = choose(gains)
    print("\nBy the rule fixed in docs/PLAN.md:", chosen or "no phrasings: they add too little", "\nIt is the fourth choice made on the same questions, which flatters it a little.")
    for book in sorted(set().union(*document)) if chosen else ():
        mine = np.array([book in d for d in document])
        report[chosen].setdefault("by document", {})[book] = by = [int(mine.sum())] + [float(hits[s][n][mine].mean()) for n in (5, SHOWN) for s in (chosen, "without")]
        print(f"  {book:<26}{by[0]:>5}  5: {by[1]:6.1%} (was {by[2]:.1%})  8: {by[3]:6.1%} (was {by[4]:.1%})")
    (folder / "scores.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"{len(rows)} questions. Gate: {GATE:.0%}.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3 or sys.argv[1] not in ("make", "score"):
        sys.exit(__doc__)
    {"make": make, "score": score}[sys.argv[1]](sys.argv[2])
