"""Makes new examples out of the ones in the new form, by changing their numbers and dates. Plan: docs/PLAN.md, 2027-01-02 (code does the sums), step 3.
Nothing it writes goes into git.

    .venv\\Scripts\\python.exe src\\vary_sums.py

Reads marked.jsonl and older_marked.jsonl in data/processed/train_sums/ and writes there:
    new_sums.jsonl    about 60. The question has other numbers, the calculator does every sum again. Where the answer weighs a result against a limit, the
                      new number falls on the other side, so that "yes" becomes "no" or the other way round; what followed the old "yes" is then cut.
    new_none.jsonl    about 30 with a number and no sum: the facts of a sum question, and then another question on the same rule, with its own answer.
"of" names the question(s) each was made from. new_drop.json, if it is there, lists new questions that were read and thrown out, with the reason.
A record is left alone whenever a number could be the rule's or the question's, or a word outside the sums depends on a number that changes.
Only rules free for new examples are used, and none that is set aside for the new test. All of it has to be judged.
"""
import json
import random
import re
import sys
from collections import Counter
from itertools import combinations

from mark_sums import left_over
from sums import MONTHS, SMALL, SPELLED, SUM, Unreadable, numbers_in, plain, settle, work_out

SEED, SUMS, NONE, TRIES, PER_RULE = 20270104, 60, 30, 4000, 2
MONTH, UNIT = "(?:" + "|".join(MONTHS) + ")", r"(?:hour|day|week|month|year)"
WORDS = {n: w for w, n in SMALL.items() if " " not in w}
TOKEN = re.compile(rf"(?P<range>\b(?P<x>\d{{1,2}}) to (?P<y>\d{{1,2}}) (?P<rm>{MONTH})\b)|(?P<date>\b(?:(?P<d>\d{{1,2}}) )?(?P<m>{MONTH})(?: (?P<yr>\d{{4}}))?\b)|(?P<money>\bN(?P<k>\d{{1,3}}(?:,\d{{3}})*)\b)"
                   rf"|(?<![\w.,/:-])(?<!scale )(?<!Scales )(?<!CONTISS )(?<!CONUAS )(?P<n>\d+|{SPELLED})\b(?![\d/%:-]|,\d|\.\d| ?%| (?:third|quarter|hundred))(?P<unit> {UNIT}\b(?!s))?", re.I)
SAY = re.compile(r"(?P<before>, so |\. So )(?P<say>yes|no|not yet)\b")
SHORT = re.compile(rf", (?:so you are|and you would be) \{{(?P<l>\d+(?: (?P<u>{UNIT})s?)?) - (?P<x>\d+)(?: {UNIT}s?)? = [^{{}}]+\}} short\. So (?:no|not yet)\.$")
WORDED = re.compile(r"\}[a-z ]*, which is (more|less)\b(?: than (\w+))?")      # a comparison told in words
DUE = re.compile(r"\b(?:when|how much(?! notice)|how early|how late|how many(?! (?:years|months|weeks|days))|latest|earliest|last day|quorum|dates?|until|deadline|limit)\b", re.I)      # with the person's own number given, these ask for a sum
LEFT = re.compile(r"\b\d+ of the \d+\b")                                       # "2 of the 3 months": a sum nobody marked


class Skip(ValueError):
    pass


def kind(m):
    """What a number in the text is, and how it is written in one way only."""
    if m["range"]:
        return "range", f"{m['x']} {m['rm']}", f"{m['y']} {m['rm']}"
    if m["date"]:
        return "date", m["d"] or "", m["m"], m["yr"] or ""
    if m["money"]:
        return "money", int(m["k"].replace(",", ""))
    n = plain(m["n"])
    return ("year" if re.fullmatch(r"(?:19|20)\d\d", n) else "number"), int(n)


def date_text(d, m, y):
    return " ".join(x for x in (d, m, y) if x)


class Swap:
    """Old values and what they become. A value that would have to become two different things stops the record."""
    def __init__(self):
        self.to = {}

    def put(self, old, new):
        if self.to.setdefault(old, new) != new:
            raise Skip("one number has two meanings")

    def date(self, old, new):
        (d, m, y), (d2, m2, y2) = old, new
        self.put(("full", d, m, y), (d2, m2, y2))
        if y and d:
            self.put(("full", d, m, ""), (d2, m2, ""))
        if y:
            self.put(("year", int(y)), int(y2))
        if not d:
            self.put(("full", "", m, ""), ("", m2, ""))

    def result(self, old, new):
        """Both as the calculator wrote them."""
        a, b = TOKEN.fullmatch(old), TOKEN.fullmatch(new)
        if not a or not b:
            if re.fullmatch(r"[a-z ]+", old):                 # less than, later than
                return
            a, b = re.fullmatch(rf"(\d+) {UNIT}s?", old), re.fullmatch(rf"(\d+) {UNIT}s?", new)
            if not a or not b:
                raise Skip("a result that is not whole")
            return self.put(("number", int(a[1])), int(b[1]))
        ka, kb = kind(a), kind(b)
        self.date(ka[1:], kb[1:]) if ka[0] == "date" else self.put(ka, kb[1])

    def text(self, text, used=None):
        """The text with every old value replaced, written the same way: figures stay figures, words stay words."""
        def one(m):
            k = kind(m)
            if k[0] == "range":
                a, b = (self.to.get(("full", *x.split(" "), "")) for x in k[1:])
                return f"{a[0]} to {b[0]} {a[1]}" if a and b else m[0]
            if k[0] == "date":
                _, d, mo, y = k
                if new := self.to.get(("full", d, mo, y)):
                    return date_text(*new)
                if y:
                    dm, year = self.to.get(("full", d, mo, ""), (d, mo, "")) if d else ("", mo, ""), self.to.get(("year", int(y)), int(y))
                    return date_text(dm[0], dm[1], str(year))
                return m[0]
            if k not in self.to:
                return m[0]
            new = self.to[k]
            if used is not None:
                used.add(k)
            if k[0] == "money":
                return f"N{new:,}"
            word = str(new) if m["n"].isdigit() else WORDS.get(new, str(new))
            unit = m["unit"] or ""
            return (word.capitalize() if m["n"][0].isupper() else word) + unit + ("s" if unit and k[1] == 1 and new != 1 else "")
        return TOKEN.sub(one, text)


def free_numbers(question, answer, rules):
    """The numbers of the question that a sum uses: those may change. Skip if it is not clear whose a number is."""
    sums = [m[1] for m in SUM.finditer(answer)]
    used, years, out = set(), set(), []
    for s in sums:
        for m in TOKEN.finditer(s):
            k = kind(m)
            used.add(k)
            if k[0] == "date" and k[3]:
                years.add(int(k[3]))
    for m in TOKEN.finditer(question):
        k = kind(m)
        if k[0] == "range":
            hit = {("date", *k[1].split(" "), ""), ("date", *k[2].split(" "), "")} <= used
        elif k[0] == "date":
            hit = k in used or k[3] and ("year", int(k[3])) in used
        else:
            hit = k in used or k[0] == "year" and k[1] in years
        if hit:
            out.append(k)
        elif k[0] in ("date", "range", "money", "year"):
            raise Skip("a date or an amount that no sum uses")
    if not out:
        raise Skip("no number of the question is in a sum")
    if len(set(out)) < len(out):
        raise Skip("the same number twice in the question")
    there = numbers_in(rules)
    if any(k[0] == "number" and str(k[1]) in there for k in out):
        raise Skip("a number of the question stands in the rule too")
    return out


def other(k, rng, near):
    """Another value of the same kind. near: how far it may move, as a share."""
    if k[0] == "range":
        m = k[1].split(" ")[1]
        a = rng.randint(1, 12)
        b = rng.randint(a + 8, 30 if m != "February" else 28)
        return [str(a), m], [str(b), m]
    if k[0] == "date":
        _, d, _, y = k
        return (d if d in ("", "1") else str(rng.randint(2, 28)), rng.choice(MONTHS), str(int(y) + rng.randint(-1, 2)) if y else "")
    if k[0] == "year":
        return k[1] + rng.choice([n for n in range(-4, 5) if n])
    low, high = k[1] * (1 - near), k[1] * (1 + near)
    step = 1
    if k[0] == "money":
        step = 10 ** (len(str(k[1])) - 2) // (1 if k[1] >= 100_000 else 2) or 1
    return max(2, round(rng.uniform(low, high + step) / step)) * step


def in_order(a, b):
    """Two dates as a person would tell them: the second comes after the first, and without a year within seven months."""
    day = lambda k: 365 * int(k[2] or 0) + 30.4 * MONTHS.index(k[1]) + int(k[0] or 1)
    return day(a) < day(b) if a[2] else 0 < (day(b) - day(a)) % 365 < 213


def attempt(question, answer, keys, rng, near):
    """(question, answer with the old wording and new numbers, the old and new words of each comparison, the swap) for one draw."""
    swap, dates = Swap(), []
    for k in keys:
        new = other(k, rng, near)
        if k[0] == "range":
            for old, n in zip(k[1:], new):
                swap.put(("full", *old.split(" "), ""), (*n, ""))
        elif k[0] == "date":
            swap.date(k[1:], new)
            dates.append((k[1:], new))
        else:
            swap.put(k, new)
    counts = [(k[1], swap.to[k]) for k in keys if k[0] in ("number", "money", "year")]
    for pairs, before in ((dates, in_order), (counts, lambda a, b: (a > b) - (a < b))):
        if any(before(a, b) != before(a2, b2) for (a, a2), (b, b2) in combinations(pairs, 2)):
            raise Skip("two numbers would change places")      # 23 votes of 21 members
    parts, end, words = [], 0, []
    for m in SUM.finditer(answer):
        parts.append(swap.text(answer[end:m.start()]))
        text, old = swap.text(m[1].strip()), m[2].strip()
        new = work_out(text)
        words += [(old, new)] if " vs " in text else []
        if new == "equal to" or new == "the same as":
            raise Skip("exactly on the limit")
        if "." in new and "." not in old or re.match(r"[01]\b", new) and not re.match(r"[01]\b", old):
            raise Skip("not a whole number, or one")
        swap.result(old, new)
        parts.append(f"{{{text} = {new}}}")
        end = m.end()
    parts.append(swap.text(answer[end:]))
    for a, b in zip(WORDED.finditer(answer), WORDED.finditer("".join(parts))):
        if not a[2] or not b[2]:
            raise Skip("more or less, told in words")
        result = [SUM.findall(t[:m.start() + 1])[-1][1].split()[0] for t, m in ((answer, a), ("".join(parts), b))]
        if (b[1] == "more") != (int(re.sub(r"\D", "", result[1])) > int(plain(b[2]))):
            raise Skip("more or less, told in words")
    return swap.text(question), "".join(parts), words


def turned(answer):
    """The answer with its yes or no the other way round, and without what followed it."""
    m = list(SAY.finditer(answer))
    if len(m) != 1:
        raise Skip("no single yes or no")
    kept = answer[:m[0].start("say")].replace("there were only ", "there were ")
    if " = less than}" in kept:
        kept = kept.replace(" is more than {", " is {")
    return f"{kept}{'no' if m[0]['say'].lower() == 'yes' else 'yes'}."


def enough(answer, question, x, rules):
    """'so you are {6 years - 4 years = 2 years} short. So no.' when there are 8 years: the same with a comparison and a yes."""
    m = SHORT.search(answer)
    two = f"{x} vs {m['l']}"
    return f"{answer[:m.start()]}, and {x} is {{{two} = {work_out(two)}}} that. So yes, as far as the {m['u'] or 'year'}s go."


def vary(record, rules, rng, turn):
    """One new example, or Skip. turn: the yes or no has to come out the other way."""
    if len(record["questions"]) != 1:
        raise Skip("more than one turn")
    question, answer = record["questions"][0], record["answers"][0]
    if LEFT.search(answer):
        raise Skip("a sum nobody marked")
    keys, short = free_numbers(question, answer, rules), SHORT.search(answer)
    if turn and not short and not (" vs " in answer and len(SAY.findall(answer)) == 1):
        raise Skip("nothing to turn")
    there, why = numbers_in(rules), Counter()
    for n in range(TRIES):
        try:
            if turn and short:
                x, limit = int(short["x"]), int(short["l"].split()[0])
                if keys != [("number", x)]:
                    raise Skip("more than one number")
                new, swap = limit + rng.randint(1, max(2, limit // 2)), Swap()
                swap.put(keys[0], new)
                q, a = swap.text(question.replace(" only ", " ")), enough(answer, question, new, rules)
            else:
                q, a, words = attempt(question, answer, keys, rng, .3 + .5 * n / TRIES)
                moved = [o != w for o, w in words]
                if any(moved) != turn or turn and not moved[-1]:
                    why["the other side of the limit"] += 1
                    continue
                a = turned(a) if turn else a
            if q == question or (numbers_in(q) - numbers_in(question)) & there:
                continue
            settle(a, f"{q} {rules}")
            if rest := left_over(a, f"{q} {rules}"):
                raise Skip(f"not accounted for: {', '.join(rest)}")
        except (Skip, Unreadable) as e:
            why[str(e) if isinstance(e, Skip) else "the calculator refuses"] += 1
            continue
        keep = {k: record[k] for k in ("kind", "staff_group", "clauses")}
        return {"sort": "sum", **keep, "questions": [q], "answers": [a], "worked_out": [m[0].strip("{}") for m in SUM.finditer(a)], "of": [question], "turned": turn}
    raise Skip(why.most_common(1)[0][0] if why else "nothing came out")


def facts(question):
    """What a person tells before asking, if a number is in it: 'I came on 5 May. Can I ...?'"""
    parts = re.split(r"(?<=[.])\s+(?=[A-Z])", question)
    told = [p for p in parts if not p.endswith("?")]
    return " ".join(told) if told and parts[-1].endswith("?") and len(told) == len(parts) - 1 and TOKEN.search(" ".join(told)) else ""


def without_a_sum(marked, others, rng):
    """The facts of a sum question with another question on the same rule that needs no number of the person."""
    out, by = [], {}
    for r in others:
        q = r["questions"][0]
        if len(r["questions"]) == 1 and len(r["clauses"]) == 1 and q.endswith("?") and len(re.findall(r"[.?!](?:\s|$)", q)) == 1 and not TOKEN.search(q) and not DUE.search(q) and not r["answers"][0].endswith("?"):
            by.setdefault(r["clauses"][0], []).append(r)
    for r in marked:
        told = facts(r["questions"][0]) if len(r["questions"]) == 1 else ""
        for o in rng.sample(mine := by.get(r["clauses"][0], []), len(mine)) if told and len(r["clauses"]) == 1 else []:
            out.append({"sort": "none", **{k: o[k] for k in ("kind", "staff_group", "clauses")}, "kind": "situation", "questions": [f"{told} {o['questions'][0][0].upper()}{o['questions'][0][1:]}"], "answers": o["answers"], "of": [r["questions"][0], o["questions"][0]]})
    return out


def pick(rows, n, rng, per_rule=PER_RULE, out_of=()):
    """n at random, no question of ours used twice and no rule more than per_rule times. out_of: thrown out; the others stay as they were drawn."""
    out, used, rules = [], set(), Counter()
    for r in rng.sample(rows, len(rows)):
        if r["questions"][0] not in out_of and len(out) < n and not used & set(r["of"]) and rules[r["clauses"][0]] < per_rule:
            out.append(r)
            used |= set(r["of"])
            rules[r["clauses"][0]] += 1
    return out


def choose(turned_ones, same, n, rng, out_of=()):
    """All that were turned, then the others, those with a comparison or an amount of money first."""
    out = pick(turned_ones, n, rng, 3, out_of)
    rank = lambda r: (" vs " not in r["answers"][0], "N" not in SUM.sub(r"\1", r["answers"][0]) and " of " not in r["answers"][0])
    rest = sorted(rng.sample(same, len(same)), key=rank)
    return out + [r for r in rest if r["questions"][0] not in out_of][:n - len(out)]


def main():
    from check_training import problems, rare, read_test, runs, too_close
    from judge_training import lines
    from mark_sums import older
    from number_examples import FOLDER as OLDER, material
    from sum_examples import FOLDER
    clauses, tests, held, practice, free, _ = material()
    aside = json.loads((FOLDER / "aside.json").read_text(encoding="utf-8"))
    shut, drop = {*aside["rules"], *aside["and their relatives"]}, FOLDER / "new_drop.json"
    dropped = json.loads(drop.read_text(encoding="utf-8")) if drop.exists() else {}
    may = lambda r: all(i in free and i not in shut for i in r["clauses"])
    marked = [r for f in ("marked", "older_marked") for r in lines(FOLDER / f"{f}.jsonl") if may(r)]
    asked = [(runs(q), rare(q)) for q in [q for r in practice for q in r["questions"]] + [q for f in (FOLDER, OLDER) for r in lines(f / "questions.jsonl") for q in r["questions"]]]
    fine = lambda r: not any(too_close(q, asked) for q in r["questions"]) and not problems([r], clauses, held, test)
    test, rng, groups, why = read_test(tests), random.Random(SEED), {True: [], False: []}, {True: Counter(), False: Counter()}
    for r in marked:
        rules = " ".join(f"{clauses[i].get('lead_in') or ''} {clauses[i]['text']}" for i in r["clauses"])
        for turn in (True, False):
            try:
                new = vary(r, rules, random.Random(f"{SEED} {turn} {r['questions'][0]}"), turn)
                groups[turn].append(new) if fine(new) else why[turn].update(["a check said no"])
            except Skip as e:
                why[turn][str(e).split(":")[0]] += 1
    taken = {q for r in marked for q in r["questions"]}
    none = [r for r in without_a_sum(marked, [r for r in older() if may(r) and r["questions"][0] not in taken], rng) if fine(r)]
    for name, rows in (("new_sums", choose(groups[True], groups[False], SUMS, rng, dropped)), ("new_none", pick(none, NONE, rng, out_of=dropped))):
        (FOLDER / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
        print(name, len(rows), "on", len({i for r in rows for i in r["clauses"]}), "rules |", sum(r.get("turned", False) for r in rows), "turned")
    for turn in (True, False):
        print("turned" if turn else "same side", len(groups[turn]), "of", len(marked), "could be made | not:", dict(why[turn].most_common()))
    print("without a sum:", len(none), "could be made")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 1:
        sys.exit(__doc__)
    main()
