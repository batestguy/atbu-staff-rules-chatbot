"""Puts the sums of judged answers between braces, by rule and without changing a word: "Four weeks from 5 May is 2 June" becomes
"Four weeks from 5 May is {5 May + 4 weeks = 2 June}". Plan: docs/PLAN.md, 2027-01-02 (code does the sums). Nothing it writes goes into git.

    .venv\\Scripts\\python.exe src\\mark_sums.py

Reads the judged number examples with a sum, leaves out those on rules set aside for the new test or a close relative, and writes in
data/processed/train_sums/: marked.jsonl (ready) and unmarked.jsonl (each with the reason; these need a writer).
An answer is ready only if the calculator gives exactly the results that the judges passed, so that staff would read the very same words ("2 days"
may stand for "two days"), and if
no number or date is left in it that stands neither in the question, nor in the rules, nor in a sum.
"""
import json
import re
import sys
from collections import Counter

from sums import MONTHS, SUM, Unreadable, numbers_in, plain, settle, work_out

MONTH = "(?:" + "|".join(MONTHS) + ")"
D = rf"(?:\d{{1,2}} )?{MONTH}(?: \d{{4}})?"
N = r"[A-Za-z]+(?:-[a-z]+)?|\d+"
U = r"(?:calendar |working |equal )?(?:hour|day|week|month|year)s?"
MONEY = r"N?\d+(?:,\d{3})*"
SHARE = r"[Oo]ne[- ](?:third|quarter|half)|[Tt]wo[- ]thirds|[Hh]alf|\d+%"
IS = r"(?:is|makes|leaves|that is|=)"


def said(text):
    """'Three calendar' months as the calculator wants them: '3'."""
    return re.sub(r"\b(calendar|working|equal) ", "", plain(text))


def length(m):
    unit = said(m["u"]).rstrip("s")
    return f"{m['a']} to {m['b']}" + ("" if unit == "day" else f" in {unit}s")


# (what the answer says, with its result as r; the sum). Tried in this order, each on what is not yet between braces.
RULES = [(re.compile(p), f) for p, f in (
    (rf"\b(?P<n>{N}) (?P<u>{U}) (?P<w>from|after|before) (?P<d>{D}) is (?P<r>{D})", lambda m: f"{m['d']} {'-' if m['w'] == 'before' else '+'} {said(m['n'])} {said(m['u'])}"),
    (rf"\b(?P<n>{N}) (?P<u>{U}) from (?P<d>{D}) ends? on (?P<r>{D})", lambda m: f"{m['d']} for {said(m['n'])} {said(m['u'])}"),
    (rf"\b(?P<a>{D}) to (?P<b>{D}) is (?P<r>\d+ (?P<u>{U}))", length),
    (rf"\b(?P<x>\d{{1,2}}) to (?P<y>\d{{1,2}}) (?P<m>{MONTH}) is (?P<r>\d+ days)", lambda m: f"{m['x']} {m['m']} to {m['y']} {m['m']}"),
    (rf"\b[Ff]rom (?P<a>\d{{4}}) to (?P<b>\d{{4}}) is (?P<r>\d+)", lambda m: f"{m['b']} - {m['a']}"),
    (rf"\b(?P<s>{SHARE}) of (?P<x>{MONEY})(?: [a-z]+)? is (?P<r>{MONEY})", lambda m: f"{said(m['s'])} of {m['x']}"),
    (rf"(?<![\w,])(?P<x>{MONEY}) over (?P<n>\d+) (?:equal )?{U} is (?P<r>{MONEY})", lambda m: f"{m['x']} / {m['n']}"),
    (rf"(?<![\w,])(?P<x>{MONEY}) \+ (?P<y>{MONEY}) = (?P<r>{MONEY})", lambda m: f"{m['x']} + {m['y']}"),
    (rf"(?<![\w,])(?P<x>{MONEY}) plus (?P<y>{MONEY}) {IS} (?P<r>{MONEY})", lambda m: f"{m['x']} + {m['y']}"),
    (rf"(?<![\w,])(?P<x>{MONEY}) minus (?P<y>{MONEY}) {IS} (?P<r>{MONEY})", lambda m: f"{m['x']} - {m['y']}"),
    (rf"\b(?P<x>{N}) months? at (?P<y>{N}) days(?: each)? is (?P<r>\d+)", lambda m: f"{said(m['x'])} x {said(m['y'])}"),
    (rf"\b(?P<n>{N}) (?P<k>hours|weeks|months) is (?P<r>(?:{N}) (?P<u>days|weeks|years))", lambda m: f"{said(m['n'])} {m['k']} in {m['u']}"),
    (rf"\b[Tt]hree years after (?P<x>\d{{4}}) is (?P<r>\d{{4}})", lambda m: f"{m['x']} + 3"),
)]
WORD_ONE = re.compile(r"\b[Oo]ne\b(?! (?:short|too|more|hour|day|week|month|year|unit)s?\b)")        # "this one": not a number
GAP = re.compile(r"(?<![\w.])(a|n?\d+) (?:(?!is |was )[a-z]+ ){0,2}(?:short|more|too (?:many|much|early|late|soon))\b(?! than)")      # "one short", "N500 a month more": a sum in words
LATER = re.compile(rf"(?P<k>\d+ years)\}}, so from (?P<d>{D})(?: [a-z]+){{1,4}} (?P<r>{D})")      # "48 months is {4 years}, so from May 2024 that is May 2028"


def braces(text):
    """The answer with every sum marked that a rule above knows and the calculator agrees with."""
    def one(make):
        def put(m):
            try:
                result = work_out(make(m))
                good = plain(result) == plain(m["r"])
            except Unreadable:
                good = False
            start, end = m.start("r") - m.start(), m.end("r") - m.start()
            return f"{m[0][:start]}{{{make(m)} = {result}}}{m[0][end:]}" if good else m[0]
        return put
    for pattern, make in RULES:
        parts = re.split(r"(\{[^{}]*\})", text)
        text = "".join(p if p.startswith("{") else pattern.sub(one(make), p) for p in parts)
    return LATER.sub(one(lambda m: f"{m['d']} + {m['k']}"), text)


def left_over(marked, sources):
    """Numbers and dates of an answer that come from nowhere: a sum that is not marked."""
    results = " | ".join(m[2] for m in SUM.finditer(marked))
    gaps = {m[0] for m in GAP.finditer(plain(SUM.sub(r"\2", marked))) if m[1].lstrip("n") not in numbers_in(results)}
    known, rest = f"{plain(sources)} | {plain(results)}", plain(WORD_ONE.sub(" ", SUM.sub(" ", marked)))
    known, rest = (re.sub(r"\d+/\d+", " ", x) for x in (known, rest))      # a share is no number of its own
    dates = {d for d in re.findall(rf"(?<!\d)\d{{1,2}} (?:{'|'.join(MONTHS).lower()})\b(?: \d{{4}})?|\b(?:{'|'.join(MONTHS).lower()}) \d{{4}}", rest)}
    return sorted(gaps) + sorted(numbers_in(rest) - numbers_in(known)) + sorted(d for d in dates if d not in known and not all(p in known for p in d.rsplit(" ", 1)))


def mark(answer, sources):
    """(the marked answer, '' if it is ready or why it is not)."""
    marked = braces(answer)
    if not SUM.search(marked):
        return marked, "no sum recognised"
    try:
        shown, _ = settle(marked, sources)
    except Unreadable as e:
        return marked, f"refused: {e}"
    if plain(shown) != plain(answer):
        return marked, "the words would change"
    rest = left_over(marked, sources)
    return marked, f"not accounted for: {', '.join(rest)}" if rest else ""


def main():
    from check_questions import load
    from judge_numbers import TRAIN, kept
    from sum_examples import FOLDER
    clauses, aside = load("second")[1], json.loads((FOLDER / "aside.json").read_text(encoding="utf-8"))
    shut = {*aside["rules"], *aside["and their relatives"]}
    every = [r for f in TRAIN for r in kept(f) if r["sort"] == "sum"]
    mine, ready, rest = [r for r in every if not shut & set(r["clauses"])], [], []
    for r in mine:
        rules = " ".join(f"{clauses[i].get('lead_in') or ''} {clauses[i]['text']}" for i in r["clauses"])
        done = [mark(a, f"{' '.join(r['questions'][:n])} {rules}") for n, a in enumerate(r["answers"], 1)]
        why = "; ".join(w for _, w in done if w)
        new = {**r, "answers": [a for a, _ in done]}
        (rest if why else ready).append({**new, "why": why, "was": r["answers"]} if why else new)
    for name, rows in (("marked", ready), ("unmarked", rest)):
        (FOLDER / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(len(every), "judged sums,", len(every) - len(mine), "left out for the new test,", len(ready), "marked,", len(rest), "not:", dict(Counter(r["why"].split(":")[0] for r in rest)))
    print(sum(len(SUM.findall(" ".join(r["answers"]))) for r in ready), "sums in the marked answers")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 1:
        sys.exit(__doc__)
    main()
