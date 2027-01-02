"""Finds the sum behind a result that an answer only states: "you need 6 years, so you are 2 years short" becomes "... so you are
{6 years - 4 years = 2 years} short", the 4 being in the question. And marks the comparison before a "so yes" or "so no".
Used by src/mark_sums.py. Plan: docs/PLAN.md, 2027-01-02 (code does the sums).

find(): every number or date of the answer that stands in no source is tried against all sums of two things from the question, the rules and the
results so far. A number of a rule counts only if the question or the answer names it too. It is marked only if exactly one sum gives it; where two do,
it is left alone. Sums with an earlier result come first, then those that join the question and a rule. The result may be right and the sum still be the wrong one, so what comes out has to be read.
compare() and verdict_last(): add a fixed phrase, and move a "yes" or "no" behind the sum. They change the answer, so it has to be judged again.
"""
import re
from functools import lru_cache
from itertools import product

import sums
from sums import MONTHS, SPELLED, SUM, Unreadable, work_out

plain, numbers_in = lru_cache(20000)(sums.plain), lru_cache(20000)(sums.numbers_in)      # the same rules come back many times

MONTH, UNIT = "(?:" + "|".join(MONTHS) + ")", r"(?:hour|day|week|month|year)"
WHOLE = rf"(?:\d{{1,2}} {MONTH}(?: \d{{4}})?|{MONTH} \d{{4}})"
MONEY = r"N\d+(?:,\d{3})*"
RANGE = re.compile(rf" (?:to|and) \d+ ({UNIT})s?\b")      # "2 to 5 years": the 2 is in years too
RANGED = re.compile(rf"(\d+) ({UNIT})s? (to|and) (\d+) \2s?\b")      # and staff may read "2 years to 5 years"
TOKEN = re.compile(rf"(?P<date>\b{WHOLE}\b)|(?P<money>\b{MONEY}\b(?! million))|(?<![\w.,/-])(?P<n>\d+(?:,\d{{3}})*(?:\.\d+)?|{SPELLED})\b(?![\d/%]|-(?:third|quarter|fifth|year)| ?%| (?:third|quarter|hundred)|\.\d)(?: (?P<unit>{UNIT}s?)\b)?", re.I)
MISSED = re.compile(r" (?:(?!is |was )[a-z]+ ){0,2}?(?:short|too (?:many|much|early|late|soon)|a month more)\b")      # what comes before it is a result, known or not


@lru_cache(20000)
def things(text, source):
    """Dates, amounts and shares of a text as the calculator reads them: (kind, how it is written, unit, source)."""
    text, out = re.sub(r" ?\(\d+\)", "", plain(text)), []
    low = "|".join(MONTHS).lower()
    def take(pattern, make):
        nonlocal text
        out.extend((*make(m), source) for m in re.finditer(pattern, text))
        text = re.sub(pattern, " ; ", text)
    take(rf"\b(?:(\d{{1,2}}) )?({low})(?: (\d{{4}}))?\b", lambda m: ("date" if m[1] or m[3] else "month", " ".join(x for x in (m[1], m[2].title(), m[3]) if x), ""))
    take(r"(?<![\w/])(\d+/\d+|\d+(?:\.\d+)?%)", lambda m: ("share", m[1], ""))
    take(r"(?<!\w)n(\d+)\b(?! million)", lambda m: ("money", f"N{int(m[1]):,}", ""))
    take(rf"(?<![\w./])(\d+)(?: (?:calendar|working|consecutive|equal|full|more|further|additional))*[ -]({UNIT})s?\b", lambda m: ("amount", m[1], m[2]))
    take(r"(?<![\w./])(\d+)\b(?![./]\d)", lambda m: ("amount", m[1], ""))
    if re.search(r"\bmajority\b|\bmore than 1/2\b", plain(text)):
        out.append(("majority", "majority", "", source))
    return tuple(dict.fromkeys(out))


def spell(t, bare=False):
    return t[1] + (f" {t[2]}{'' if t[1] == '1' else 's'}" if t[2] and not bare else "")


def sums_of_two(a, b, want, unit):
    """Every sum the calculator could be given for these two, for a result of this kind."""
    kinds = a[0], b[0]
    if want == "date":
        if kinds == ("date", "amount") and b[2]:
            return [f"{a[1]} {s} {spell(b)}" for s in "+-"] + [f"{a[1]} for {spell(b)}"]
        return []
    if want == "amount" and kinds == ("date", "date"):
        return [f"{a[1]} to {b[1]}" + ("" if unit == "day" else f" in {unit}s")] if unit in ("day", "month", "year") else []
    if kinds == ("share", want) and b[2] == unit:
        return [f"{how}{a[1]} of {spell(b)}" for how in ("", "at least ", "at most ")]
    if kinds == ("majority", "amount") and want == "amount" and not unit:
        return [f"majority of {b[1]}"]
    if want == "money":
        out = [f"{a[1]} {s} {b[1]}" for s in "+-"] if kinds == ("money", "money") else []
        return out + ([f"{a[1]} {s} {b[1]}" for s in "x/"] if kinds == ("money", "amount") else [])
    if kinds != ("amount", "amount"):
        return []
    year = len(a[1]) == 4 and a[1][:2] in ("19", "20")
    if year and len(b[1]) == 4:
        return [f"{a[1]} - {b[1]}"] if unit in ("year", "") else []
    if year:                                                  # 2024 + 2 years: a year of the calendar, no length
        return [f"{a[1]} {s} {b[1]}" for s in "+-" if b[2] in ("year", "") and not unit and len(b[1]) < 3]
    if len(b[1]) == 4 and b[1][:2] in ("19", "20"):
        return []
    if unit:
        out = [f"{spell(a)} {s} {spell(b)}" for s in "+-" if {a[2], b[2]} <= {unit, ""} and unit in (a[2], b[2])]
        return out + ([f"{spell(a)} x {b[1]}"] if a[2] == unit and b[2] != unit else [])
    return [f"{a[1]} {s} {b[1]}" for s in "+-" if not (a[2] and b[2] and a[2] != b[2])] + ([f"{a[1]} x {b[1]}"] if a[1] != b[1] else [])


def candidates(said, want, unit, known, values=frozenset()):
    """The sums that give what is said, the likeliest group first and only that group."""
    def good(text):
        try:
            return plain(work_out(text)) == plain(said) or " - " in text and plain(work_out(text)) + f" {unit}s" == plain(said)
        except Unreadable:
            return False
    groups = {}
    asked = {x[:2] for x in known if x[3] == "question"}
    home = lambda x: "question" if x[3] == "rules" and x[:2] in asked else x[3]      # a number that stands in both speaks for no sum
    itself = lambda x: x[3] == "rules" and x[0] == want and plain(x[1]) == plain(said).split()[0]
    for a, b in product(known, known):
        if itself(a) or itself(b):                            # 4 - 2 = 2: the result is no reason for itself
            continue
        rank = (0, False, False, False) if len(a[1]) == len(b[1]) == 4 and a[1][:2] == b[1][:2] == "20" else (-(a[3] == "result") - (b[3] == "result"), a[0] == "share" and key(a[1]) not in values, home(a) == home(b), bool(unit) and a[0] == b[0] == "amount" and a[2] != b[2])
        for text in sums_of_two(a, b, want, unit):
            if good(text):
                groups.setdefault(rank, {})[key(text)] = text
    if want == "amount" and unit:
        for a in known:
            if a[0] == "amount" and a[2] not in ("", unit) and good(text := f"{spell(a)} in {unit}s"):
                groups.setdefault((-(a[3] == "result"), False, False, False), {})[key(text)] = text
    return list(groups[min(groups)].values()) if groups else []


def key(text):
    """a + b and b + a are one sum; so are half and 50%, and a share that needs no rounding with one that is rounded."""
    text = plain(re.sub(r"^at (?:least|most) ", "", text)).replace("50%", "1/2").replace("25%", "1/4")
    return tuple(sorted(re.split(r" ([+x]) ", text))) if re.search(r" [+x] ", text) else text


def rounded(options, rules):
    """'at least' and 'at most' only where the share does not come out whole; key() has kept the last one tried."""
    out = []
    for text in options:
        short = re.sub(r"^at (?:least|most) ", "", text)
        if short != text and plain(work_out(short)) == plain(work_out(text)):
            text = short
        out.append(text)
    return out


def find(answer, question, rules):
    """(the answer with the sums found, what was tried and not found or found twice)."""
    known_text, missing = f"{plain(question)} | {plain(rules)}", []
    named = {x[:3] for x in things(f"{question} ; {answer}", "")}
    values = {(k, v) for k, v, _ in named}
    known = [*things(question, "question")] + [x for x in things(rules, "rules") if x[:2] in values or x[0] in ("share", "majority")]
    known_numbers, out = numbers_in(question) | numbers_in(rules), []
    for part in re.split(r"(\{[^{}]*\})", answer):
        if m := SUM.fullmatch(part):
            known += things(m[2], "result")
            known_text += f" | {plain(m[2])}"
            known_numbers = known_numbers | numbers_in(m[2])
            out.append(part)
            continue
        end, text = 0, ""
        for m in TOKEN.finditer(part):
            said, want = m[0], "date" if m["date"] else "money" if m["money"] else "amount"
            unit = (m["unit"] or "").rstrip("s").lower()
            if want == "amount" and not unit and (more := RANGE.match(part, m.end())):
                unit = more[1]
                said = f"{said} {unit}{'' if said == '1' else 's'}"
            lost = MISSED.match(part, m.end())
            if said.lower().startswith("one") and not unit and not lost:
                continue
            there = plain(said) in known_text if want == "date" else numbers_in(said) <= known_numbers
            if there and not lost:
                continue
            options = rounded(candidates(said, want, unit, known, {key(v) for _, v in values}), rules)
            if len(options) != 1:
                missing.append(f"{said}: {' or '.join(options) or 'no sum gives it'}")
                continue
            result = work_out(options[0])
            text += f"{part[end:m.start()]}{{{options[0]} = {result}}}"
            end = m.end()
            known += things(result, "result")
            known_text += f" | {plain(result)}"
            known_numbers = known_numbers | numbers_in(result)
        out.append(text + part[end:])
    return "".join(out), missing


AMOUNT = rf"(?:N\d+(?:,\d{{3}})*|\d+(?: {UNIT}s?)?)"
SAID = rf"(?P<sum>\{{[^{{}}]+= (?P<r>{WHOLE}|{AMOUNT})\}})(?P<unit> years)?(?P<mid>(?! )|(?! and | so ) [a-z ]+?)"
VERDICT = re.compile(rf"{SAID}(?:, which is (?:more|less)|, and (?P<y>\d+) is (?:more|less))?, so (?P<say>yes|no)\b(?:(?P<sep>, )(?P<with>with |by )?(?P<x>{WHOLE}|N\d+(?:,\d{{3}})*|\d+)\b(?P<is> is\b)?)?")
COUNTED = re.compile(rf"{SAID}, and (?:you had|there were only) (?P<y>\d+)\. So (?P<say>yes|no)\.$")       # the older answers end like this
ENDED = re.compile(rf"{SAID}\. So (?P<say>yes|no)\.$")
FIRST = re.compile(r"(Yes|No|Not yet)\. (?=\S)")


def one_date(question, used, like):
    """The only date of the question that the sum did not use, if it is of the same kind as the result."""
    left = [d for k, d, _, _ in things(question, "") if k == "date" and d not in used]
    return left[0] if len(left) == 1 and len(left[0].split()) == len(like.split()) else ""


def limit(before, rules, result):
    """The only number of the answer so far that the result can be held against: an earlier result, or one of the same kind from the rule alone."""
    r, = things(result, "")
    earlier = [x for m in SUM.finditer(before) for x in things(m[2], "") if x[0] == r[0] and x[2] == r[2]]
    there = {x[:3] for x in things(rules, "")}
    named = [x for x in things(SUM.sub(" ; ", before), "") if x[0] == r[0] and x[2] == r[2] and x[:3] in there]
    found = {spell(x) for x in (earlier if r[0] == "money" else named)}
    return found.pop() if len(found) == 1 else ""


def dated_as_asked(x, question):
    """'20 October' as the question has it: '20 October 2026'."""
    full = {d for k, d, _, _ in things(question, "") if k == "date" and d.startswith(f"{x} ")}
    return full.pop() if len(full) == 1 else x


def length_over(text):
    """What is left of a limit ('9 - 7') is not held against that limit. 2026 - 2010 is a length like any other."""
    return " - " in text and not re.search(r"\b(?:19|20)\d\d - (?:19|20)\d\d\b", text)


def held(m, against):
    """16 years, where the sum gave only the 16, is held against 15 and not 15 years: the calculator takes a result as it came out."""
    return f"{m['r']} vs {against.split()[0] if m['unit'] else against}"


def compare(answer, question, rules):
    """'... is {5 May + 4 weeks = 2 June}, so yes, 1 June is in time' with the comparison marked before the yes."""
    def one(m):
        result, before = m["r"] + (m["unit"] or ""), answer[:m.start()]
        x = m["y"] or m["x"]
        dated = re.search(MONTH, m["r"])
        if x and bool(re.search(MONTH, x)) != bool(dated) or x and result.startswith("N") != x.startswith("N"):
            x = ""
        if not x and dated:
            x = one_date(question, m["sum"], m["r"])
        against = m["r"] if x else limit(before, rules, result)
        if not against or " vs " in m["sum"] or not x and length_over(m["sum"]):
            return m[0]
        given = dated_as_asked(x, question) if x and dated else x
        for two in (f"{given} vs {against}", f"{given} vs {m['sum'][1:].split(' =')[0]}") if x else (held(m, against),):
            try:
                word = work_out(two)
                break
            except Unreadable:
                word = ""
        if not word:
            return m[0]
        said = f", and {x} is {{{two} = {word}}} that" if x else f", which is {{{two} = {word}}} {against}"
        after = m[0][m.end("say") - m.start():]
        if x and x == m["x"] and m["is"] and not m["with"]:
            after = ", it is"
        return f"{m['sum']}{m['unit'] or ''}{m['mid']}{said}, so {m['say']}{after}"
    def last(m):
        result = m["r"] + (m["unit"] or "")
        if "y" in m.groupdict():
            return f"{m[0][:m.start('y') - m.start()]}{m['y']}, which is {{{m['y']} vs {m['r']} = {work_out(m['y'] + ' vs ' + m['r'])}}} {m['r']}. So {m['say']}."
        against = "" if re.search(MONTH, m["r"]) or length_over(m["sum"]) else limit(answer[:m.start()], rules, result)
        return f"{m['sum']}{m['unit'] or ''}{m['mid']}, which is {{{held(m, against)} = {work_out(held(m, against))}}} {against}. So {m['say']}." if against else m[0]
    return ENDED.sub(last, COUNTED.sub(last, VERDICT.sub(one, answer)))


def verdict_last(answer):
    """An answer with a sum does not open with yes or no: that comes after the sum."""
    m = FIRST.match(answer)
    return f"{answer[m.end():]} So {m[1].lower()}." if m and SUM.search(answer) else answer
