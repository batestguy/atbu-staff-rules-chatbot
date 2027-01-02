"""New questions through the whole system (live search, DeepSeek, Reader, code checks), read by AI readers who do not know who wrote which answer. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\live_check.py run          asks data/processed/live_check/questions.jsonl; go on after an interruption with the same line
    .venv\\Scripts\\python.exe src\\live_check.py sheets       two sheets in data/processed/live_check/; the key goes to .tmp/, never show it to a reader
    .venv\\Scripts\\python.exe src\\live_check.py mark         after the readers have written said_a1.json, said_b1.json, said_a2.json and said_b2.json

A sheet gives each question, the rules shown with it and those it rests on, and answers in random order: what staff would see, the same without its "yes" or "no",
spoiled answers, and some of our own right ones. What we expect is not on the sheet. Limits and rules of the marking: docs/PLAN.md, 2027-01-02, "60 new questions".
"""
import json
import random
import sys
import time
from collections import Counter

from check_questions import ROOT
from judge_questions import good_judge, read, write
from score_practice import split
from steps import NOT_COVERED, VERDICT, no_verdict

OUT, KEY = ROOT / "data" / "processed" / "live_check", ROOT / ".tmp" / "live_check_key_{}.json"
SAID, SPOILED, OURS, SEED = ("right", "incomplete", "wrong"), 20, 8, 20270102      # SPOILED and OURS: for each of the two sheets
MANY = 0.10         # from this share of wrong ones on, "yes" and "no" are better left out


def key_of(k):
    return KEY.with_name(KEY.name.format(k))


def questions():
    return [json.loads(line) for line in (OUT / "questions.jsonl").read_text(encoding="utf-8").splitlines()]


def run():
    from datetime import datetime, timezone
    from graph import build, our_search
    from phrasings import dear
    from reader import Reader
    if dear(datetime.now(timezone.utc)):
        sys.exit("DeepSeek costs double now. Wait until 11:00 in Nigeria.")
    done = read(OUT / "answers.json", [])
    with Reader() as reader:
        graph = build(*our_search(), reader)
        for q in questions()[len(done):]:
            for attempt in range(3):        # a dropped line is not what is measured here
                began, turns, said = time.monotonic(), [q["question"]], []
                got = graph.invoke({"turns": turns, "said": said})
                if got["ask"] or got["explanation"].endswith("?"):
                    turns, said = [*turns, f"I am {'junior' if any('junior' in i for i in q['needed']) else 'senior'} staff."], [got["ask"] or got["explanation"]]
                    got = graph.invoke({"turns": turns, "said": said})
                if not got["trouble"] and not reader.trouble:
                    break
            done.append({"n": q["n"], "turns": turns, "rules": [r["id"] for r in got["rules"]], "by": got["by"], "trouble": got["trouble"] or reader.trouble,
                         **{k: got[k] for k in ("ask", "written", "explanation", "note")}, "seconds": round(time.monotonic() - began, 1)})
            write(OUT / "answers.json", done)
            print(len(done), "of 60,", done[-1]["seconds"], "s,", got["by"], done[-1]["trouble"], flush=True)


def kind_of(answer):
    """What staff saw: an explanation with or without "yes" or "no", a decline, or the rules alone."""
    if answer["explanation"]:
        return "yes" if (m := VERDICT.match(answer["explanation"])) and m.group().lower() == "yes" else "no" if m else "plain"
    return "declined" if answer["note"] == NOT_COVERED else "hidden"


def seen(answer):
    """{who: words} for the sheet. Nothing if the explanation was hidden: then staff saw the rules alone."""
    if (kind := kind_of(answer)) == "hidden":
        return {}
    if kind == "declined":
        return {"system": "The rules found do not answer this. Ask the Registry."}
    body = split(answer["explanation"])[0]
    return {"system": body, **({"without": left} if kind in ("yes", "no") and (left := no_verdict(body)) else {})}


def sheets(rows, answers, text_of, seed=SEED):
    """[(text, key)] for two sheets. text_of(ids) gives the words of the rules."""
    rng, order, out = random.Random(seed), list(rows), []
    rng.shuffle(order)
    for mine in (order[0::2], order[1::2]):
        picked = rng.sample([q["n"] for q in mine], SPOILED + OURS)
        spoiled, ours = set(picked[:SPOILED]), set(picked[SPOILED:])
        text, key = [], {}
        for q in mine:
            a = answers[q["n"]]
            items = {}
            for who, words in [*seen(a).items(), *([("spoiled", q["spoiled"])] if q["n"] in spoiled else []), *([("ours", q["right"])] if q["n"] in ours else [])]:
                items.setdefault(" ".join(words.split()), []).append(who)
            if not items:
                continue
            ids = list(dict.fromkeys([*a["rules"], *q["needed"]]))
            rng.shuffle(ids)
            text.append(f"######## QUESTION: {' / '.join(a['turns'])}\n\nRULES\n\n{text_of(ids)}\n")
            some = list(items.items())
            rng.shuffle(some)
            for words, who in some:
                key[str(len(key) + 1)] = {"n": q["n"], "who": who}
                text.append(f"ANSWER {len(key)}: {words}\n")
        out.append(("\n".join(text), key))
    return out


def both(key, a, b):
    """{who: {n: (verdict of a, verdict of b)}}"""
    for said in (a, b):
        if set(said) != set(key) or any(v.split(":")[0] not in SAID for v in said.values()):
            raise ValueError(f"every answer needs one verdict of {SAID}; look at {sorted(set(key) ^ set(said), key=int)}")
    out = {}
    for i, k in key.items():
        for who in k["who"]:
            out.setdefault(who, {})[k["n"]] = a[i].split(":")[0], b[i].split(":")[0]
    return out


def settled(pair):
    """Right or wrong only if both say so; one wrong against a right or incomplete is doubtful."""
    return pair[0] if pair[0] == pair[1] else "doubtful" if "wrong" in pair else "incomplete"


def advice(openings, wrong, wrong_without):
    """Fixed before any answer existed: leave out "yes" and "no" if one in ten or more is wrong and at most half of these are still wrong without it."""
    if not openings or wrong / openings < MANY:
        return "keep"
    return "leave out" if wrong_without <= wrong / 2 else "look for another remedy"


def mark():
    rows, answers = {q["n"]: q for q in questions()}, {a["n"]: a for a in read(OUT / "answers.json", None)}
    marks = {}
    for k in (1, 2):
        key, said = read(key_of(k), None), [read(OUT / f"said_{j}{k}.json", None) for j in "ab"]
        got = both(key, *said)
        for j, name in enumerate("ab"):
            caught = [n for n, p in got["spoiled"].items() if p[j] != "right"]
            print(f"reader {name}, sheet {k}: caught {len(caught)} of {len(got['spoiled'])} spoiled; called {sum(p[j] == 'wrong' for p in got['ours'].values())} of our {len(got['ours'])} right ones wrong")
            if not good_judge(caught, list(got["spoiled"])):
                sys.exit(f"Reader {name} missed too much on sheet {k}. Give the sheet to a new agent.")
        for who, by in got.items():
            marks.setdefault(who, {}).update(by)
    final = {who: {n: settled(p) for n, p in by.items()} for who, by in marks.items()}
    kinds = {n: kind_of(a) for n, a in answers.items()}
    print("\nwhat staff saw:", dict(Counter(kinds.values())))
    for sort in ("no", "yes", "open", "none"):
        mine = [n for n in rows if rows[n]["sort"] == sort]
        print(f"  {sort}: {len(mine)} questions,", dict(Counter(final["system"].get(n, "rules alone") for n in mine)), "| seen:", dict(Counter(kinds[n] for n in mine)))
    opened = [n for n in kinds if kinds[n] in ("yes", "no")]
    wrong = [n for n in opened if final["system"][n] == "wrong"]
    still = [n for n in wrong if final.get("without", {}).get(n) in ("wrong", "doubtful")]
    print(f"\nopen with yes or no: {len(opened)}; wrong by both readers {len(wrong)} ({', '.join(kinds[n] for n in wrong)}), doubtful {sum(final['system'][n] == 'doubtful' for n in opened)}")
    print("the same answers without yes or no:", dict(Counter(final["without"].get(n, "nothing left") for n in opened)), "| of the wrong ones still wrong or doubtful:", len(still))
    needed = [n for n in rows if rows[n]["needed"]]
    print("the rule it rests on was among the 8 shown:", sum(set(rows[n]["needed"]) <= set(answers[n]["rules"]) for n in needed), "of", len(needed))
    print("readers agree word for word on", sum(a == b for by in marks.values() for a, b in by.values()), "of", sum(len(by) for by in marks.values()))
    print("\nBY THE RULE FIXED BEFOREHAND:", advice(len(opened), len(wrong), len(still)))
    write(OUT / "marks.json", {"readers": marks, "settled": final, "seen": kinds})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    step = (sys.argv + [""])[1]
    if step == "run":
        run()
    elif step == "sheets":
        from prompts import with_rules
        from search import documents, read_clauses
        clauses = {c["id"]: c for c in read_clauses(documents(False))}
        for k, (text, key) in enumerate(sheets(questions(), {a["n"]: a for a in read(OUT / "answers.json", None)}, lambda ids: with_rules([clauses[i] for i in ids], "").split("\n\nQUESTION")[0].removeprefix("RULES\n\n")), 1):
            (OUT / f"sheet_{k}.txt").write_text(text, encoding="utf-8", newline="\n")
            write(key_of(k), key)
            print(OUT / f"sheet_{k}.txt", len(text), "letters,", len(key), "answers")
    elif step == "mark":
        mark()
    else:
        sys.exit(__doc__)
