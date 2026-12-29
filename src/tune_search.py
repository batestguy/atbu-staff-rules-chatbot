"""Prepare the training of the search model on Colab, and score what comes back.

    .venv\\Scripts\\python.exe src\\tune_search.py make search-1       fills runs/search-1/ (never in git)
    then, in WSL:  notebooks/run_alone_on_colab.sh tune_search search-1
    .venv\\Scripts\\python.exe src\\tune_search.py score search-1      how often every needed rule is shown, and the setting to use
    .venv\\Scripts\\python.exe src\\tune_search.py finish search-1 hard search-1-final      fills a run that trains "hard" on all the questions
    then, in WSL:  notebooks/run_alone_on_colab.sh finish_search search-1-final

The rules are cut into 5 parts. Each question is scored by a model that trained on neither its rules nor close relatives of them (relatives()
says what that means), because the staff will ask about rules that no practice question covers. Rules kept out of training for a locked test,
and their close relatives, are searched like all others, but never used to train, not even as a wrong example.
"""
import hashlib
import json
import sys
from collections import Counter, defaultdict

import numpy as np

from check_questions import ROOT, off_limits, words
from score_search import GATE, KEPT, books, shares
from search import ASK, DEPTH, PLAIN_MODEL, PROCESSED, Embedder, Search, cached_vectors, documents, merge, query, read_clauses, searched_text, terms

PARTS = 5
ALIKE = 0.5         # rules sharing this much of their words are close relatives, and so are rules with ...
RUN = 15            # ... this many words in a row the same, and a rule and the words that introduce it
HARD = 8            # wrong rules the search now ranks high, given with each question
MERGES = {"both": (1, 1), "meaning": (0, 1), "meaning x2": (1, 2), "meaning x3": (1, 3)}      # weights of word and meaning search, simplest first
SHOWN, CLOSE = 8, 0.01      # docs/PLAN.md, 2026-12-29: chosen on the first 8, and within 1 point the simplest wins
SETTINGS = {"seed": 3407, "batch": 32, "learning_rate": 3e-5, "max_tokens": 512,
            "bge": ["BAAI/bge-small-en-v1.5", "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"],
            "trials": {"plain": {"epochs": 3, "hard": 0}, "hard": {"epochs": 3, "hard": 1}, "hard-long": {"epochs": 6, "hard": 1}},
            "others": {"embeddinggemma-2": ["google/embeddinggemma-2", "f9972ac22e696a105c482202646979e33e4b5a1e", "SearchQuery", "Document"],
                       "Qwen3-Embedding-0.6B": ["Qwen/Qwen3-Embedding-0.6B", "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3", "query", None]}}


def relatives(rules, share=ALIKE, run=RUN):
    """Pairs of rules so close that training on one teaches the other: near copies, a long run of the same words, or one introduces the other."""
    own = [(c["id"], set(terms(c["text"])), words(c["text"]), " ".join(words(c.get("lead_in") or ""))) for c in rules]
    out, runs = set(), defaultdict(list)
    for n, (i, a, text, lead) in enumerate(own):
        for at in {tuple(text[k:k + run]) for k in range(len(text) - run + 1)}:
            runs[at].append(i)
        for j, b, other, above in own[:n]:
            small, large = sorted((len(a), len(b)))
            if small and small >= share * large and len(a & b) >= share * len(a | b):
                out.add((i, j))
            elif len(other) > 5 and lead and " ".join(other) in lead or len(text) > 5 and above and " ".join(text) in above:
                out.add((i, j))
    return sorted(out | {(b, a) for same in runs.values() for n, b in enumerate(same) for a in same[:n]})


def groups(ids, pairs):
    """Join everything that is linked, directly or through others."""
    top = {i: i for i in ids}

    def find(i):
        while top[i] != i:
            i = top[i]
        return i
    for a, b in pairs:
        top[find(a)] = find(b)
    out = defaultdict(list)
    for i in ids:
        out[find(i)].append(i)
    return list(out.values())


def cut(rules, records, pairs, parts=PARTS):
    """{rule: part}. Close relatives, and rules needed for the same question, stay together. The parts get about the same number of questions."""
    known = {c["id"] for c in rules}
    together = [(r["clauses"][0], i) for r in records for i in r["clauses"][1:]]
    asked = Counter(i for r in records for i in r["clauses"])
    load, out = [0] * parts, {}
    for g in sorted(groups(sorted(known), pairs + together), key=lambda g: (-sum(asked[i] for i in g), g)):
        k = load.index(min(load))
        load[k] += sum(asked[i] for i in g) + 0.01 * len(g)
        out.update(dict.fromkeys(g, k))
    return out


def wrong_but_near(ranked, needed, close, never, n=HARD):
    """The best-ranked rules that are wrong for this question. A close relative of a right rule may be right too, so it is left out."""
    skip = set(needed) | {j for i in needed for j in close[i]}
    return [i for i in ranked if i not in skip and not never(i)][:n]


def read_records():
    return [r for r in map(json.loads, KEPT.read_text(encoding="utf-8").splitlines()) if r["clauses"]]


def open_all():
    """The untrained model: what every training starts from and is compared with."""
    embed = Embedder(PLAIN_MODEL, threads=4)
    return Search(read_clauses(documents()), embed, lambda t, e: cached_vectors(t, e, PROCESSED / "vectors")), embed


def first_vectors(records, embed):
    asked = sorted({ASK + query(r["questions"]) for r in records})
    return dict(zip(asked, cached_vectors(asked, embed, PROCESSED / "vectors", "questions")))


def make(name):
    out = ROOT / "runs" / name
    if (out / "config.json").exists():
        sys.exit(f"{out} already exists. Runs are never overwritten.")
    records, (search, embed), held_out = read_records(), open_all(), off_limits()[1]
    pairs, vectors, close = relatives(search.clauses), first_vectors(records, embed), defaultdict(set)
    part = cut(search.clauses, records, pairs)
    for a, b in pairs:
        close[a].add(b)
        close[b].add(a)
    never = lambda i: held_out(i) or any(map(held_out, close[i]))
    questions = []
    for r in records:
        assert not any(map(held_out, r["clauses"])), "a rule kept out of training is in a training example"
        q = query(r["questions"])
        ranked = [search.clauses[i]["id"] for i in search.ranked(q, "both", vectors[ASK + q])]
        questions.append({"text": q, "needed": r["clauses"], "part": part[r["clauses"][0]], "train": not any(map(never, r["clauses"])),
                          "wrong": wrong_but_near(ranked, r["clauses"], close, never)})
    out.mkdir(parents=True, exist_ok=True)
    files = {"rules.jsonl": [{"id": c["id"], "text": searched_text(c), "part": part[c["id"]]} for c in search.clauses], "questions.jsonl": questions}
    sums = {}
    for f, rows in files.items():
        (out / f).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
        sums[f] = hashlib.sha256((out / f).read_bytes()).hexdigest()
    (out / "config.json").write_text(json.dumps({"run": name, "parts": PARTS, "ask": ASK, **SETTINGS, "data_sha256": sums}, indent=1), encoding="utf-8", newline="\n")
    print(len(questions), "questions in parts of", sorted(Counter(q["part"] for q in questions).items()), "and", len(part), "rules;",
          sum(not q["train"] for q in questions), "questions are scored but not trained on: their rules are too close to those of a locked test")


def choose(shares_at_8):
    """{(training, merge): share}, the simplest training first. Of the settings within a point of the best, the simplest."""
    best = max(shares_at_8.values())
    order = lambda s: (list(SETTINGS["trials"]).index(s[0]), list(MERGES).index(s[1]))
    return min((s for s, share in shares_at_8.items() if share >= best - CLOSE - 1e-9), key=order)


def finish(scored, training, name):
    """Fill a run that trains one of the scored trainings on all the questions, with nothing left out for scoring."""
    old, out = ROOT / "runs" / scored, ROOT / "runs" / name
    config = json.loads((old / "config.json").read_text(encoding="utf-8"))
    if (out / "config.json").exists() or training not in config["trials"]:
        sys.exit(f"{out} already exists, or {scored} has no training called {training}.")
    out.mkdir(parents=True, exist_ok=True)
    for f, checksum in config["data_sha256"].items():
        data = (old / f).read_bytes()
        assert hashlib.sha256(data).hexdigest() == checksum, f"{f} has changed since {scored} was made"
        (out / f).write_bytes(data)
    (out / "config.json").write_text(json.dumps({**config, "run": name, "from": scored, "chosen": training}, indent=1), encoding="utf-8", newline="\n")
    print(f"{out}: trains '{training}' on all the questions")


def score(name):
    """Each .npz holds rules_<k> and questions_<k> for part k, or rules and questions for a model that was not trained."""
    folder, (search, embed) = ROOT / "runs" / name, open_all()
    rows = [json.loads(line) for line in (folder / "questions.jsonl").read_text(encoding="utf-8").splitlines()]
    records = [{"questions": [r["text"]], "clauses": r["needed"], "kind": "question"} for r in rows]      # those of the run, even if there are more by now
    rules_then = [json.loads(line) for line in (folder / "rules.jsonl").read_text(encoding="utf-8").splitlines()]
    ids = [r["id"] for r in rules_then]
    if [(r["id"], r["text"]) for r in rules_then] != [(c["id"], searched_text(c)) for c in search.clauses]:
        sys.exit("The rules have changed since this run was made.")
    first, report, at_8 = first_vectors(records, embed), {}, {}
    own = {"bge-small as it was": (lambda k: search.vectors, [first[ASK + r["text"]] for r in rows])}
    for path in sorted(folder.glob("vectors-*.npz")):
        z = {k: v.astype(np.float32) for k, v in np.load(path).items()}        # half precision is very slow to multiply
        if "rules" in z:
            own[path.stem[8:]] = (lambda k, z=z: z["rules"], z["questions"])
        else:
            place, asked = Counter(), []
            for r in rows:
                asked.append(z[f"questions_{r['part']}"][place[r["part"]]])
                place[r["part"]] += 1
            own[path.stem[8:]] = (lambda k, z=z: z[f"rules_{k}"], asked)
    number, by_words = {id(r): n for n, r in enumerate(records)}, [search.words.ranked(r["text"]) for r in rows]
    ids = np.array(ids)
    for label, (rules, asked) in own.items():
        for how, weights in MERGES.items():
            found = []
            for r, by_word, v in zip(rows, by_words, asked, strict=True):
                near = np.argsort(-(rules(r["part"]) @ np.asarray(v, dtype=np.float32)), kind="stable")[:DEPTH].tolist()
                found.append(ids[merge(near) if how == "meaning" else merge(by_word, near, weights=weights)].tolist())
            rank = lambda r: found[number[id(r)]]
            by = shares(records, rank)[0]
            staff = shares([r for r in records if books(r) == {"staff rules"}], rank)[0]["all"]
            other = [r for r in records if books(r) != {"staff rules"}]
            report[f"{label}, {how}"] = {"all": by["all"], "staff rules": staff, **({"other documents": shares(other, rank)[0]["all"]} if other else {}),
                                          "by document": {k: v for k, v in by.items() if k in set().union(*map(books, records))}}
            if label in SETTINGS["trials"]:
                at_8[label, how] = by["all"][SHOWN]
            print(f"{label + ', ' + how:<36}" + "  ".join(f"{k}: {by['all'][k]:6.1%}" for k in (1, 3, 5, 8, 20)) + f"  staff at 5: {staff[5]:6.1%}"
                  + (f"  others at 5: {report[f'{label}, {how}']['other documents'][5]:6.1%}" if other else ""), flush=True)
    if len(at_8) == len(SETTINGS["trials"]) * len(MERGES):
        label, how = report["chosen"] = choose(at_8)
        print(f"\nChosen by the rule fixed in docs/PLAN.md: {label}, {how}. Choosing on the same questions flatters it a little. By document:")
        for book, s in report[f"{label}, {how}"]["by document"].items():
            old = report["bge-small as it was, both"]["by document"][book]
            print(f"  {book:<26}{s['questions']:>5}  5: {s[5]:6.1%} (was {old[5]:.1%})  8: {s[8]:6.1%} (was {old[8]:.1%})")
    else:
        print("\nNothing is chosen yet: some trainings are missing.")
    (folder / "scores.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"{len(records)} questions, chats searched with all the user's messages. Gate: {GATE:.0%}.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2 or len(sys.argv) != {"make": 3, "score": 3, "finish": 5}.get(sys.argv[1]):
        sys.exit(__doc__)
    {"make": make, "score": score, "finish": finish}[sys.argv[1]](*sys.argv[2:])
