"""Does DeepSeek as manager show the needed rules as often as the fixed steps do? docs/PLAN.md, 2026-12-30.

    .venv\\Scripts\\python.exe src\\score_manager.py work            200 practice questions to work on the instructions; may be run again
    .venv\\Scripts\\python.exe src\\score_manager.py gate            1,000 others, run once with the instructions frozen
    .venv\\Scripts\\python.exe src\\score_manager.py second          1,000 more, only if the gate was failed and the instructions changed once
    .venv\\Scripts\\python.exe src\\score_manager.py time            50 questions one after the other with the real search, for the time only

It sends practice questions and rules to DeepSeek (the owner's permission of 2026-12-27) and costs money: run it after 11:00 on weekdays. The first
search comes from runs/phrasings-1, each question searched by models that left out its part. The manager's own searches use the untrained model.
Results go to runs/manager/ (never in git).
"""
import hashlib
import json
import random
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np

import manager
from check_questions import ROOT
from graph import build
from phrasings import cost, dear
from phrasings_full import final_orders, interval
from rerank import read
from search import query, searched_text
from steps import SHOWN
from tune_search import groups, open_all, read_records, relatives

FIRST, OUT = "phrasings-1", ROOT / "runs" / "manager"
SIZES, SEED, AT_ONCE = {"work": 200, "gate": 1000, "second": 1000}, 3407, 16


def split(needed, pairs, sizes=SIZES):
    """{set: question numbers}. Questions resting on the same rules, or on close relatives, are never in two sets."""
    ids = sorted({i for n in needed for i in n} | {i for p in pairs for i in p})
    family = {i: g for g, some in enumerate(groups(ids, [*pairs, *((n[0], i) for n in needed for i in n[1:])])) for i in some}
    by = {}
    for n, some in enumerate(needed):
        by.setdefault(family[some[0]], []).append(n)
    order, out, names = list(by.values()), {s: [] for s in sizes}, list(sizes)
    random.Random(SEED).shuffle(order)
    for some in order:
        while names and len(out[names[0]]) >= sizes[names[0]]:
            names.pop(0)
        if not names:
            break
        out[names[0]] += some[:sizes[names[0]] - len(out[names[0]])]      # what does not fit is used nowhere
    return out


def frozen():
    return hashlib.sha256((manager.INSTRUCTIONS + manager.LAST + str((manager.MODEL, SHOWN))).encode()).hexdigest()[:16]


def material():
    folder = ROOT / "runs" / FIRST
    rules, rows, records, (search, _) = read(folder / "rules.jsonl"), read(folder / "questions.jsonl"), read_records(), open_all()
    assert [(r["id"], r["text"]) for r in rules] == [(c["id"], searched_text(c)) for c in search.clauses], "the rules have changed since the run was made"
    assert [query(r["questions"]) for r in records] == [r["text"] for r in rows], "the practice questions have changed since the run was made"
    setting = json.loads((folder / "scores.json").read_text(encoding="utf-8"))["chosen"] or "without"
    return search, records, final_orders(rows, folder)[setting], setting


def report(rows):
    ok = lambda key: np.array([set(r["needed"]) <= set(r[key][:SHOWN]) for r in rows])
    mine, fixed, picked = ok("manager"), ok("fixed"), np.array([set(r["needed"]) <= set(r["picked"]) for r in rows])
    low, high = interval(mine, fixed, [min(r["needed"]) for r in rows])
    return {"questions": len(rows), "manager": int(mine.sum()), "fixed steps": int(fixed.sum()), "won": int((mine & ~fixed).sum()), "lost": int((fixed & ~mine).sum()),
            "gain, 95% interval": [round(100 * float(x), 2) for x in (mine.mean() - fixed.mean(), low, high)], "passes": bool(mine.sum() >= fixed.sum()),
            "every needed rule among its own picks": int(picked.sum()), "picks for a question": round(float(np.mean([len(r["picked"]) for r in rows])), 1),
            "searched again": sum(bool(r["asked"]) for r in rows), "asked senior or junior": sum(r["ask"] for r in rows), "picked nothing": sum(not r["picked"] and not r["trouble"] for r in rows),
            "fell back": dict(Counter(r["trouble"] for r in rows if r["trouble"])), "dollars at the low price": round(cost([{"usage": u} for r in rows for u in r["use"]]), 3)}


def run(which):
    path = OUT / f"{which}-{frozen()}.jsonl"
    if which != "work" and any(OUT.glob(f"{which}-*.jsonl")):
        sys.exit(f"'{which}' has been run. It is run once.")
    if dear(datetime.now(timezone.utc)):
        sys.exit("DeepSeek costs double now. Wait until 11:00 in Nigeria.")
    search, records, first, setting = material()
    chosen, lock = split([r["clauses"] for r in records], relatives(search.clauses))[which], threading.Lock()

    def again(text):
        with lock:
            return [search.clauses[i] for i in search.ranked(text)]

    def one(n):
        found = [search.clauses[i] for i in first[n]]
        got = build(lambda turns: found, again).invoke({"turns": records[n]["questions"]})
        return {"question": records[n]["questions"], "kind": records[n]["kind"], "needed": records[n]["clauses"], "fixed": [r["id"] for r in found[:SHOWN]], "manager": [r["id"] for r in got["rules"]],
                "picked": [r["id"] for r in got["picked"]], "asked": got["asked"], "ask": bool(got["ask"]), "trouble": got["trouble"], "use": got["manager"].use}
    with ThreadPoolExecutor(AT_ONCE) as pool:
        rows = list(pool.map(one, chosen))
    OUT.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    out = {"set": which, "date": datetime.now().isoformat(timespec="minutes"), "model": manager.MODEL, "instructions": frozen(), "first search": f"{FIRST}, {setting}", **report(rows)}
    path.with_suffix(".json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out.items():
        print(f"  {k}: {v}")


def clock(n=50):
    from graph import our_search
    records, app, took, by = read_records(), build(*our_search()), [], Counter()
    for r in random.Random(SEED).sample(records, n):
        began = time.monotonic()
        by[app.invoke({"turns": r["questions"]})["by"]] += 1
        took.append(time.monotonic() - began)
    print(f"{n} questions: typical {np.median(took):.1f} s, slowest {max(took):.1f} s; cards within 8 s for {np.mean(np.array(took) <= 8):.0%}; {dict(by)}. For the time only: this search has seen the questions.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2 or sys.argv[1] not in (*SIZES, "time"):
        sys.exit(__doc__)
    clock() if sys.argv[1] == "time" else run(sys.argv[1])
