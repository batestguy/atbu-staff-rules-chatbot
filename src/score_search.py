"""How often does the search show every rule a question needs? Practice material only; the locked test is never read.

    .venv\\Scripts\\python.exe src\\score_search.py [--all] [--save label]

The questions are all the kept training examples (data/processed/train/kept.jsonl), not only the 120 set aside for practice. AI wrote
them from the rules, so they share words with the rules and flatter the search. This scores the untrained model with both searches counted
the same: the one in use learned from these very questions, so its honest figure comes from src/tune_search.py score.
Without --all it searches the staff rules only and asks only the questions they answer. With --all it searches all eight documents, asks
everything and gives the staff questions a row of their own. --save writes data/processed/search_scores/<label>.json with the figures, the settings and the
checksums of what was used.
"""
import hashlib
import json
import sys
from collections import Counter, defaultdict

from check_questions import ROOT
from search import ASK, PLAIN_MODEL, PROCESSED, Embedder, Search, cached_vectors, documents, query, read_clauses, terms

KEPT = PROCESSED / "train" / "kept.jsonl"
PLACES = (1, 3, 5, 8, 10, 20)
GATE = 0.95         # docs/PLAN.md, at the number of rules the Reader is shown


def books(record):
    """The rows a question counts in, by document. The staff rules are one row."""
    return {"staff rules" if i.startswith("cos-") else i.split(":")[0] for i in record["clauses"]}


def shares(records, rank, places=PLACES):
    """rank gives rule ids, best first. Return {kind: {place: share with every needed rule shown}} and the misses at 5."""
    hits, missed = defaultdict(lambda: defaultdict(list)), []
    for r in records:
        found = rank(r)
        for k in places:
            ok = set(r["clauses"]) <= set(found[:k])
            for kind in ("all", r["kind"], *books(r)):
                hits[kind][k].append(ok)
            if k == 5 and not ok:
                missed.append({"questions": r["questions"], "kind": r["kind"], "needed": r["clauses"], "found": found[:5]})
    return {kind: {"questions": len(next(iter(by.values()))), **{k: sum(v) / len(v) for k, v in by.items()}} for kind, by in hits.items()}, missed


def near_copies(clauses, share=0.6):
    """{rule: the rule in the other book that shares most of its words}, for rules that have one."""
    own = {c["id"]: set(terms(c["text"])) for c in clauses}
    out = {}
    for c in clauses:
        others = [(len(own[c["id"]] & own[d["id"]]) / max(1, len(own[c["id"]] | own[d["id"]])), d["id"])
                  for d in clauses if d["staff_group"] != c["staff_group"]]
        if others and max(others)[0] >= share:
            out[c["id"]] = max(others)[1]
    return out


def why(missed, clauses):
    """What was shown instead of the rules that were missed."""
    by, copies, out = {c["id"]: c for c in clauses}, near_copies(clauses), Counter()
    place = lambda i: (by[i]["doc_id"], by[i]["chapter"])
    for m in missed:
        lacking = [i for i in m["needed"] if i not in m["found"]]
        out["the near copy from the other book" if all(copies.get(i) in m["found"] for i in lacking) else
            "another rule from the right chapter" if all(place(i) in map(place, m["found"]) for i in lacking) else "something else"] += 1
    return dict(out)


def row(name, s):
    return f"  {name:<28}{s['questions']:>5}  " + "  ".join(f"{k}: {s[k]:6.1%}" for k in PLACES)


def main():
    records = [json.loads(line) for line in KEPT.read_text(encoding="utf-8").splitlines()]
    records = [r for r in records if r["clauses"] and ("--all" in sys.argv or books(r) == {"staff rules"})]
    single, chats = [r for r in records if len(r["questions"]) == 1], [r for r in records if len(r["questions"]) > 1]
    embed, folder = Embedder(PLAIN_MODEL, threads=4), PROCESSED / "vectors"
    search = Search(read_clauses(documents("--all" not in sys.argv)), embed, lambda t, e: cached_vectors(t, e, folder))
    known = {c["id"] for c in search.clauses}
    print(f"{len(search.clauses)} rules; {len(single)} single questions; {len(chats)} chats; "
          f"{len({i for r in records for i in r['clauses']} - known)} needed rules that can never be shown")
    asked = sorted({ASK + q for r in records for q in (r["questions"][-1], query(r["questions"]))})
    vectors = dict(zip(asked, cached_vectors(asked, embed, folder, "questions")))
    report = {}
    for how in ("words", "meaning", "both"):
        def rank(r, text=None):
            q = text or query(r["questions"])
            return [search.clauses[i]["id"] for i in search.ranked(q, how, vectors[ASK + q])]
        report[how], missed = shares(single, rank)
        report[how]["chats, last message only"] = shares(chats, lambda r: rank(r, r["questions"][-1]))[0]["all"]
        report[how]["chats, all messages"] = shares(chats, rank)[0]["all"]
        report[how]["THE GATE: singles and chats"] = shares(records, rank)[0]["all"]
        print(f"\n{how}: share of questions with every needed rule in the first ...")
        for name, s in report[how].items():
            print(row(name, s))
    instead = why(missed, search.clauses)
    print(f"\nboth: {len(missed)} single questions missed at 5; shown instead: {instead}")
    staff = [m for m in missed if books({"clauses": m["needed"]}) == {"staff rules"}]
    print("rules from the other documents among the first 5 of a missed staff question:", sum(not i.startswith("cos-") for m in staff for i in m["found"]), "of", 5 * len(staff))
    print("needed rules missed most often at 5, both:", Counter(i for m in missed for i in m["needed"] if i not in m["found"]).most_common(6))
    if "--save" in sys.argv:
        out = PROCESSED / "search_scores"
        out.mkdir(exist_ok=True)
        label = sys.argv[sys.argv.index("--save") + 1]
        sums = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (KEPT, *(PROCESSED / f for f in documents("--all" not in sys.argv)), ROOT / "src" / "search.py", ROOT / "src" / "score_search.py", PLAIN_MODEL / "onnx" / "model.onnx")}
        (out / f"{label}.json").write_text(json.dumps({"command": "src/score_search.py " + " ".join(sys.argv[1:]), "sha256": sums, "scores": report, "shown instead at 5, both": instead,
                                                       "missed at 5, both": missed}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
