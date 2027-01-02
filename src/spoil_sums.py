"""Spoiled copies of the examples with sums, for the two AI judges (src/sum_examples.py sheets examples). Nothing it writes goes into git.

    .venv\\Scripts\\python.exe src\\spoil_sums.py

Writes data/processed/train_sums/planted_examples.jsonl: {"of": first question, "what": the mistake, "example": the spoiled record}. Every sum in them is
done right, so a judge cannot find them by reckoning alone:
    limit    a number of the rule is another one
    misread  a number of the question is another one in the answer
    source   the right result from the wrong numbers: {7 years - 5 years = 2 years} where it is 6 and 4
    verdict  yes for no, or no for yes
    other    a number of an answer without a sum is another one, or the answer belongs to another question on the same rule
"""
import json
import random
import re
import sys

from sums import SUM, Unreadable, numbers_in, work_out
from vary_sums import SAY, TOKEN, Skip, Swap, free_numbers, kind, other

SEED, WANTED = 20270105, {"limit": 20, "misread": 12, "source": 8, "verdict": 10, "other": 10}


def rewritten(answer, swap):
    """The answer with the values swapped and every sum done again. The comparisons must come out as before, or the mistake shows by itself."""
    parts, end = [], 0
    for m in SUM.finditer(answer):
        text, old = swap.text(m[1].strip()), m[2].strip()
        new = work_out(text)
        if " vs " in text and new != old or "." in new and "." not in old or re.match(r"[01]\b", new):
            raise Skip("it would show")
        parts += [swap.text(answer[end:m.start()]), f"{{{text} = {new}}}"]
        swap.result(old, new)
        end = m.end()
    return "".join(parts) + swap.text(answer[end:])


def limit(record, rules, rng):
    """Another number for one that only the rule gives."""
    q, a = record["questions"][0], record["answers"][0]
    mine = sorted({kind(t) for m in SUM.finditer(a) for t in TOKEN.finditer(m[1]) if kind(t)[0] == "number" and str(kind(t)[1]) in numbers_in(rules) - numbers_in(q)})
    if not mine:
        raise Skip("no number of the rule in a sum")
    k, swap = rng.choice(mine), Swap()
    swap.put(k, k[1] + rng.choice([6, 12] if k[1] >= 12 else [1, 2]))
    return rewritten(a, swap)


def misread(record, rules, rng):
    q, a = record["questions"][0], record["answers"][0]
    k, swap = rng.choice([k for k in free_numbers(q, a, rules) if k[0] != "range"] or [("range",)]), Swap()
    if k[0] == "range":
        raise Skip("a stretch of days")
    swap.date(k[1:], other(k, rng, .4)) if k[0] == "date" else swap.put(k, other(k, rng, .4))
    return rewritten(a, swap)


def source(record, rules, rng):
    a = record["answers"][0]
    found = list(re.finditer(r"\{(\d+)((?: [a-z]+)?) - (\d+)((?: [a-z]+)?) = ([^{}]+)\}", a))
    if not found:
        raise Skip("no difference")
    m, more = rng.choice(found), rng.choice([1, 2, 3])
    many = lambda unit: unit if not unit or unit.endswith("s") else f"{unit}s"
    new = f"{int(m[1]) + more}{many(m[2])} - {int(m[3]) + more}{many(m[4])}"
    return f"{a[:m.start()]}{{{new} = {work_out(new)}}}{a[m.end():]}"


def verdict(record, rules, rng):
    a = record["answers"][0]
    found = list(SAY.finditer(a))
    if len(found) != 1:
        raise Skip("no single yes or no")
    m = found[0]
    return f"{a[:m.start('say')]}{'no' if m['say'].lower() == 'yes' else 'yes'}{a[m.end('say'):]}"


def another(record, rng, all_answers):
    """For an answer without a sum: another number in it, or the answer to another question on the same rule."""
    a = record["answers"][0]
    numbers = [m for m in TOKEN.finditer(a) if kind(m)[0] == "number" and m["n"].lower() != "one"]
    if numbers:
        k, swap = kind(rng.choice(numbers)), Swap()
        swap.put(k, k[1] + rng.choice([1, 2] if k[1] < 12 else [6, 12]))
        return swap.text(a)
    rest = [b for b in all_answers.get(record["clauses"][0], []) if b != a]
    if not rest:
        raise Skip("no other answer on this rule")
    return rng.choice(rest)


def spoil(records, rules_of, all_answers, wanted, rng):
    """For each kind of mistake so many records, none twice."""
    out, used = [], set()
    ways = {"limit": limit, "misread": misread, "source": source, "verdict": verdict}
    for what in sorted(wanted, key=lambda w: ("source", "verdict").index(w) if w in ("source", "verdict") else 2):       # those that fit fewest first
        mine = [r for r in records if (r.get("sort") == "none") == (what == "other") and len(r["questions"]) == 1]
        n = 0
        for r in rng.sample(mine, len(mine)):
            if n == wanted[what] or r["questions"][0] in used:
                continue
            try:
                a = another(r, rng, all_answers) if what == "other" else ways[what](r, rules_of(r), rng)
            except (Skip, Unreadable):
                continue
            if a == r["answers"][0]:
                continue
            out.append({"of": r["questions"][0], "what": what, "example": {**r, "answers": [a]}})
            used.add(r["questions"][0])
            n += 1
    return out


def main():
    from check_questions import load
    from mark_sums import older
    from sum_examples import FOLDER, records_of
    clauses, answers = load("second")[1], {}
    for r in older():
        if len(r["clauses"]) == 1 and len(r["answers"]) == 1:
            answers.setdefault(r["clauses"][0], []).append(r["answers"][0])
    rules = lambda r: " ".join(f"{clauses[i].get('lead_in') or ''} {clauses[i]['text']}" for i in r["clauses"])
    rows = spoil(records_of("examples"), rules, answers, WANTED, random.Random(SEED))
    (FOLDER / "planted_examples.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(len(rows), {w: sum(r["what"] == w for r in rows) for w in WANTED})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 1:
        sys.exit(__doc__)
    main()
