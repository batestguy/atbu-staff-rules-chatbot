"""Puts the sums of Reader's examples between braces, by rule: "Four weeks from 5 May is 2 June" becomes
"Four weeks from 5 May is {5 May + 4 weeks = 2 June}". Plan: docs/PLAN.md, 2027-01-02 (code does the sums). Nothing it writes goes into git.

    .venv\\Scripts\\python.exe src\\mark_sums.py

Two groups: the judged number examples with a sum, and the older examples that state a worked-out number. Those on rules set aside for the new test or
on a close relative are left out. Practice questions are never touched. Writes in data/processed/train_sums/:
    marked.jsonl, older_marked.jsonl        ready; "was" holds the old answers, "changed" is true if a comparison was added or a yes or no moved
    unmarked.jsonl, older_unmarked.jsonl    each with the reason; these need a writer, or go
    older_out.json                          older examples that must leave the training set, because they rest on a rule of the new test
First the sums the answer writes out (RULES below), then those it only states the result of (find_sums.py). Up to there staff would read the very same
words ("2 days" may stand for "two days"); an answer is ready only if the calculator agrees with every result, and if no number or date is left in it
that stands neither in the question, nor in the rules, nor in a sum. Then the comparisons are marked. All of it has to be judged again: the result may
be right and the sum behind it the wrong one.
"""
import json
import re
import sys
from collections import Counter

from find_sums import RANGED, compare, find, verdict_last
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
    (rf"\b(?P<x>{N}) times (?P<y>{N}) is (?P<r>\d+)", lambda m: f"{said(m['x'])} x {said(m['y'])}"),
    (rf"\b(?P<x>{N}) months? at (?P<y>{N}) days(?: each)? is (?P<r>\d+)", lambda m: f"{said(m['x'])} x {said(m['y'])}"),
    (rf"\b(?P<n>{N}) (?P<k>hours|weeks|months) is (?P<r>(?:{N}) (?P<u>days|weeks|years))", lambda m: f"{said(m['n'])} {m['k']} in {m['u']}"),
    (rf"\b[Tt]hree years after (?P<x>\d{{4}}) is (?P<r>\d{{4}})", lambda m: f"{m['x']} + 3"),
)]
WORD_ONE = re.compile(r"\b(?:[Tt]he|[Tt]hose|[Tt]hese) two\b|\b[Oo]ne\b(?! (?:short|too|more|hour|day|week|month|year|unit)s?\b)")        # "this one", "those two": not a number
GAP = re.compile(r"(?<![\w.])(a|n?\d+) (?:(?!is |was )[a-z]+ ){0,2}(?:short|too (?:many|much|early|late|soon))\b|(?<![\w.])(n?\d+) a month more\b")      # "one short", "N500 a month more": a sum in words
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
    gaps = {m[0] for m in GAP.finditer(plain(SUM.sub(r"\2", marked))) if (m[1] or m[2]).lstrip("n") not in numbers_in(results)}
    known, rest = f"{plain(sources)} | {plain(results)}", plain(WORD_ONE.sub(" ", SUM.sub(" ", marked)))
    known, rest = (re.sub(r"\d+/\d+", " ", x) for x in (known, rest))      # a share is no number of its own
    dates = {d for d in re.findall(rf"(?<!\d)\d{{1,2}} (?:{'|'.join(MONTHS).lower()})\b(?: \d{{4}})?|\b(?:{'|'.join(MONTHS).lower()}) \d{{4}}", rest)}
    return sorted(gaps) + sorted(numbers_in(rest) - numbers_in(known)) + sorted(d for d in dates if d not in known and not all(p in known for p in d.rsplit(" ", 1)))


def same_words(shown, answer):
    return RANGED.sub(r"\1 \3 \4 \2s", plain(shown)) == plain(answer)


def mark(answer, sources, question=None):
    """(the marked answer, '' if it is ready or why it is not). With the question apart from the rules, sums that are only stated are looked for too."""
    marked = braces(answer)
    if question is not None:
        marked, _ = find(marked, question, sources)
        sources = f"{question} {sources}"
    if not SUM.search(marked):
        return marked, "no sum recognised"
    try:
        shown, _ = settle(marked, sources)
    except Unreadable as e:
        return marked, f"refused: {e}"
    if not same_words(shown, answer):
        return marked, "the words would change"
    rest = left_over(marked, sources)
    return marked, f"not accounted for: {', '.join(rest)}" if rest else ""


def whole(record, clauses, last=False):
    """(the example with its sums and comparisons marked, why it is not ready). last: a yes or no goes behind the sum."""
    rules = " ".join(f"{clauses[i].get('lead_in') or ''} {clauses[i]['text']}" for i in record["clauses"])
    out, why, changed, sums = [], [], False, 0
    for n, a in enumerate(record["answers"], 1):
        asked = " ".join(record["questions"][:n])
        marked, no = mark(a, rules, asked)
        if no == "no sum recognised" and len(record["answers"]) > 1 and not left_over(a, f"{asked} {rules}"):
            no = ""                                   # one turn of several without a sum
        new = compare(verdict_last(marked) if last else marked, asked, rules) if not no else marked
        if not no:
            settle(new, f"{asked} {rules}")           # the comparisons too must come out
        changed, sums = changed or new != marked, sums + len(SUM.findall(new))
        out.append(new)
        why += [no] if no else []
    return {**record, "answers": out, "was": record["answers"], "changed": changed}, "; ".join(why) or ("" if sums else "no sum recognised")


def states_a_result(record, clauses):
    """An older answer with a number or a date that stands neither in the question nor in the rules."""
    rules = " ".join(f"{clauses[i].get('lead_in') or ''} {clauses[i]['text']} {clauses[i]['section']}" for i in record["clauses"])
    for n, a in enumerate(record["answers"], 1):
        asked = " ".join(record["questions"][:n])
        marked, lost = find(a, asked, rules)
        if SUM.search(marked) or [x for x in lost if not re.match(r"(?:one|two)\b", x, re.I)]:
            return True
    return False


def older():
    """The older examples in use that need no practice question: as src/build_training.py takes them, and the judged number examples without a sum."""
    from build_training import DRAFT, OUT
    from judge_numbers import TRAIN, kept
    from reader_sets import ALL, read
    practice = {q for r in read(ALL.format("practice")) for q in r["questions"]}
    rows = [json.loads(x) for x in (OUT / "kept.jsonl").read_text(encoding="utf-8").splitlines()] + [r for f in TRAIN for r in kept(f) if r["sort"] != "sum"]
    return [r for r in rows if r["clauses"] and not practice & set(r["questions"])]


def main():
    from check_questions import load
    from judge_numbers import TRAIN, kept
    from sum_examples import FOLDER
    clauses, aside = load("second")[1], json.loads((FOLDER / "aside.json").read_text(encoding="utf-8"))
    shut = {*aside["rules"], *aside["and their relatives"]}
    def put(name, rows):
        (FOLDER / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    for prefix, every in (("", [r for f in TRAIN for r in kept(f) if r["sort"] == "sum"]), ("older_", [r for r in older() if states_a_result(r, clauses)])):
        mine, ready, rest = [r for r in every if not shut & set(r["clauses"])], [], []
        for r in mine:
            new, why = whole(r, clauses, last=bool(prefix))
            (rest if why else ready).append({**new, "why": why} if why else new)
        put(f"{prefix}marked", ready)
        put(f"{prefix}unmarked", rest)
        if prefix:
            gone = [r["questions"][0] for r in every if shut & set(r["clauses"])]
            (FOLDER / "older_out.json").write_text(json.dumps(gone, ensure_ascii=False, indent=1), encoding="utf-8")
        print(prefix or "judged", len(every), "|", len(every) - len(mine), "left out for the new test |", len(ready), "marked,", sum(r["changed"] for r in ready),
              "of them with a changed wording,", sum(len(SUM.findall(" ".join(r["answers"]))) for r in ready), "sums |", len(rest), "not:", dict(Counter(r["why"].split(":")[0] for r in rest)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 1:
        sys.exit(__doc__)
    main()
