"""Prepare the training of the search model on Colab, and score what comes back.

    .venv\\Scripts\\python.exe src\\tune_search.py make search-1       fills runs/search-1/ (never in git)
    then, in WSL:  notebooks/run_on_colab.sh tune_search search-1
    .venv\\Scripts\\python.exe src\\tune_search.py score search-1      how often every needed rule is shown

The rules are cut into 5 parts. Each question is scored by a model that trained on neither its rules nor near copies of them, because the
staff will ask about rules that no practice question covers. Rules kept out of training for a locked test are searched like all others,
but never used to train, not even as a wrong example.
"""
import hashlib
import json
import sys
from collections import Counter, defaultdict

import numpy as np

from check_questions import ROOT, off_limits
from score_search import GATE, KEPT, books, shares
from search import ASK, DEPTH, PROCESSED, Embedder, Search, cached_vectors, documents, merge, query, read_clauses, searched_text, terms

PARTS = 5
ALIKE = 0.6         # rules sharing this much of their words are near copies and stay in the same part
HARD = 4            # wrong rules the search now ranks high, given with each question
SETTINGS = {"seed": 3407, "batch": 32, "learning_rate": 3e-5, "max_tokens": 512,
            "bge": ["BAAI/bge-small-en-v1.5", "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"],
            "trials": {"plain": {"epochs": 3, "hard": 0}, "hard": {"epochs": 3, "hard": 1}, "hard-long": {"epochs": 6, "hard": 1}},
            "others": {"embeddinggemma-2": ["google/embeddinggemma-2", "f9972ac22e696a105c482202646979e33e4b5a1e", "SearchQuery", "Document"],
                       "Qwen3-Embedding-0.6B": ["Qwen/Qwen3-Embedding-0.6B", "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3", "query", None]}}


def alike(rules, share=ALIKE):
    """Pairs of rules that say nearly the same."""
    own = [(c["id"], set(terms(c["text"]))) for c in rules]
    return [(i, j) for n, (i, a) in enumerate(own) for j, b in own[:n] if a and len(a & b) >= share * len(a | b)]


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


def cut(rules, records, parts=PARTS):
    """{rule: part}. Near copies, and rules needed for the same question, stay together. The parts get about the same number of questions."""
    known = {c["id"] for c in rules}
    together = [(r["clauses"][0], i) for r in records for i in r["clauses"][1:]]
    asked = Counter(i for r in records for i in r["clauses"])
    load, out = [0] * parts, {}
    for g in sorted(groups(sorted(known), alike(rules) + together), key=lambda g: (-sum(asked[i] for i in g), g)):
        k = load.index(min(load))
        load[k] += sum(asked[i] for i in g) + 0.01 * len(g)
        out.update(dict.fromkeys(g, k))
    return out


def wrong_but_near(ranked, needed, copies, never, n=HARD):
    """The best-ranked rules that are wrong for this question. A near copy of a right rule may be right too, so it is left out."""
    skip = set(needed) | {j for i in needed for j in copies[i]}
    return [i for i in ranked if i not in skip and not never(i)][:n]


def read_records():
    return [r for r in map(json.loads, KEPT.read_text(encoding="utf-8").splitlines()) if r["clauses"]]


def open_all():
    embed = Embedder(threads=4)
    return Search(read_clauses(documents()), embed, lambda t, e: cached_vectors(t, e, PROCESSED / "vectors")), embed


def first_vectors(records, embed):
    asked = sorted({ASK + query(r["questions"]) for r in records})
    return dict(zip(asked, cached_vectors(asked, embed, PROCESSED / "vectors", "questions")))


def make(name):
    out = ROOT / "runs" / name
    if (out / "config.json").exists():
        sys.exit(f"{out} already exists. Runs are never overwritten.")
    records, (search, embed), never = read_records(), open_all(), off_limits()[1]
    part, vectors = cut(search.clauses, records), first_vectors(records, embed)
    copies = defaultdict(set)
    for a, b in alike(search.clauses):
        copies[a].add(b)
        copies[b].add(a)
    questions = []
    for r in records:
        assert not any(map(never, r["clauses"])), "a rule kept out of training is in a training example"
        q = query(r["questions"])
        ranked = [search.clauses[i]["id"] for i in search.ranked(q, "both", vectors[ASK + q])]
        questions.append({"text": q, "needed": r["clauses"], "part": part[r["clauses"][0]], "wrong": wrong_but_near(ranked, r["clauses"], copies, never)})
    out.mkdir(parents=True, exist_ok=True)
    files = {"rules.jsonl": [{"id": c["id"], "text": searched_text(c), "part": part[c["id"]]} for c in search.clauses], "questions.jsonl": questions}
    sums = {}
    for f, rows in files.items():
        (out / f).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
        sums[f] = hashlib.sha256((out / f).read_bytes()).hexdigest()
    (out / "config.json").write_text(json.dumps({"run": name, "parts": PARTS, "ask": ASK, **SETTINGS, "data_sha256": sums}, indent=1), encoding="utf-8", newline="\n")
    print(len(questions), "questions in parts of", sorted(Counter(q["part"] for q in questions).items()), "and", len(part), "rules")


def score(name):
    """Each .npz holds rules_<k> and questions_<k> for part k, or rules and questions for a model that was not trained."""
    folder, (search, embed) = ROOT / "runs" / name, open_all()
    rows = [json.loads(line) for line in (folder / "questions.jsonl").read_text(encoding="utf-8").splitlines()]
    records = [{"questions": [r["text"]], "clauses": r["needed"], "kind": "question"} for r in rows]      # those of the run, even if there are more by now
    ids = [json.loads(line)["id"] for line in (folder / "rules.jsonl").read_text(encoding="utf-8").splitlines()]
    if ids != [c["id"] for c in search.clauses]:
        sys.exit("The rules have changed since this run was made.")
    first, report = first_vectors(records, embed), {}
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
        for how in ("meaning", "both"):
            found = []
            for r, words, v in zip(rows, by_words, asked, strict=True):
                near = np.argsort(-(rules(r["part"]) @ np.asarray(v, dtype=np.float32)), kind="stable")[:DEPTH].tolist()
                found.append(ids[merge(near) if how == "meaning" else merge(words, near)].tolist())
            rank = lambda r: found[number[id(r)]]
            by = shares(records, rank)[0]
            staff = shares([r for r in records if books(r) == {"staff rules"}], rank)[0]["all"]
            other = [r for r in records if books(r) != {"staff rules"}]
            report[f"{label}, {how}"] = {"all": by["all"], "staff rules": staff, **({"other documents": shares(other, rank)[0]["all"]} if other else {})}
            print(f"{label + ', ' + how:<36}" + "  ".join(f"{k}: {by['all'][k]:6.1%}" for k in (1, 3, 5, 8, 20)) + f"  staff at 5: {staff[5]:6.1%}"
                  + (f"  others at 5: {report[f'{label}, {how}']['other documents'][5]:6.1%}" if other else ""), flush=True)
    (folder / "scores.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"{len(records)} questions, chats searched with all the user's messages. Gate: {GATE:.0%}.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3 or sys.argv[1] not in ("make", "score"):
        sys.exit(__doc__)
    {"make": make, "score": score}[sys.argv[1]](sys.argv[2])
