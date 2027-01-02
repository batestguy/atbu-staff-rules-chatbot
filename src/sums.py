"""The calculator for Reader's sums. Reader writes the sum, code writes the result: "{5 May + 4 weeks =" becomes "{5 May + 4 weeks = 2 June}",
and staff see "2 June". Why, and what it may do: docs/PLAN.md, 2027-01-02. No internet, no model, nothing but Python: the phone needs the same.

    .venv\\Scripts\\python.exe src\\sums.py "5 May + 4 weeks"

What it reads (one of these, or two with " vs " between them):
    5 May 2026 + 4 weeks        a date or a month, plus or minus periods; a month added keeps the day, or takes the month's last day
    1 May 2026 for 2 years      the last day of a period that starts on that day: 30 April 2028; renewed once: 1 May 2026 for 2 years + 2 years
    3 June to 30 June           days, counting both; add "in months" or "in years" for whole ones
    48 months in years          also hours, days and weeks, if it comes out whole
    75% of 28, 1/3 of N240,000  put "at least" before it to round up to a whole number, "at most" to round down
    majority of 40              the smallest whole number that is more than half: 21
    smaller of 50 and 40        also larger, earlier, later
    N65,000 + N20,000           + - x /, with spaces around them
    19 vs 21                    less than, more than, equal to; for dates earlier than, later than, the same as
It never guesses: whatever it cannot read, or what could come out in two ways, raises Unreadable, and the explanation is then hidden.
A date without a year is refused where a leap year would change the result.
"""
import re
import sys
from calendar import monthrange
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from math import ceil, floor

MONTHS = "January February March April May June July August September October November December".split()
MONTH, UNIT = "(" + "|".join(MONTHS) + ")", r"(hour|day|week|month|year)s?"
BASES = (2025, 2027, 2028)      # a date without a year is tried in each: no leap day near, one in the next year, one in its own
HALF_YEAR = 183
OPEN, SUM = re.compile(r"\{([^{}=]+)=\s*$"), re.compile(r"\{([^{}=]+)=([^{}=]*)\}")
MOST = 8                        # sums in one answer


class Unreadable(ValueError):
    pass


def no(text):
    raise Unreadable(text.strip())


class When:
    """A day, or a month as a whole. year is False if none was given; the date then holds the year being tried."""
    def __init__(self, day, whole_month, year):
        self.day, self.whole_month, self.year = day, whole_month, year

    def like(self, day):
        return When(day, self.whole_month, self.year)

    def __str__(self):
        return ("" if self.whole_month else f"{self.day.day} ") + MONTHS[self.day.month - 1] + (f" {self.day.year}" if self.year else "")


class Amount:
    def __init__(self, n, money=False, unit=""):
        self.n, self.money, self.unit = Fraction(n), money, unit

    def __str__(self):
        n = Decimal(self.n.numerator) / Decimal(self.n.denominator)
        whole = self.n.denominator == 1
        n = n.quantize(Decimal("1" if whole else "0.01"), ROUND_HALF_UP)
        text = f"{n:,}" if self.money else str(n) if whole else str(n).rstrip("0").rstrip(".")
        return ("N" if self.money else "") + text + (f" {self.unit}{'' if self.n == 1 else 's'}" if self.unit else "")


def same_day(year, month, day):
    return date(year, month, min(day, monthrange(year, month)[1]))


def moved(when, n, unit):
    """The date n units later (or earlier), and whether that month lacks the day."""
    d = when.day
    if unit in ("day", "week"):
        if when.whole_month:
            no("days added to a whole month")
        return when.like(d + timedelta(days=n * (7 if unit == "week" else 1))), False
    if unit == "hour":
        no("hours added to a date")
    count = d.year * 12 + d.month - 1 + n * (12 if unit == "year" else 1)
    if not 12 * 1900 <= count < 12 * 2200:
        no("a year out of range")
    new = same_day(count // 12, count % 12 + 1, d.day)
    return when.like(new), new.day != d.day


def read_when(text, base):
    m = re.fullmatch(rf"(?:(\d{{1,2}}) )?{MONTH}(?: (\d{{4}}))?", text.strip())
    if not m:
        return None
    try:
        return When(date(int(m[3] or base), MONTHS.index(m[2]) + 1, int(m[1] or 1)), not m[1], bool(m[3]))
    except ValueError:
        no(text)


def read_amount(text):
    m = re.fullmatch(rf"(N?)(\d+|\d{{1,3}}(?:,\d{{3}})+)(\.\d+)?(?: {UNIT})?", text.strip())
    return Amount(Fraction(m[2].replace(",", "") + (m[3] or "")), bool(m[1]), m[4] or "") if m else None


def alike(a, b):
    """The unit and the money sign of two amounts that are added or compared. One may leave them out; they may not differ."""
    if a.unit and b.unit and a.unit != b.unit or (a.money, b.money) in ((True, False), (False, True)) or a.money and (a.unit or b.unit):
        no("two different kinds of number")
    return a.money, a.unit or b.unit


def reckon(text):
    """A chain of numbers with + - x /; x and / go first."""
    parts = re.split(r" ([-+−x×*/÷]) ", text.strip())
    values = [read_amount(p) or no(text) for p in parts[::2]]
    signs = [{"−": "-", "×": "x", "*": "x", "÷": "/"}.get(s, s) for s in parts[1::2]]
    left, adds = [values[0]], []
    for s, v in zip(signs, values[1:]):
        if s in "+-":
            left.append(v)
            adds.append(s)
            continue
        a = left[-1]
        if s == "x":
            if a.money and v.money or a.unit and v.unit:
                no(text)
            left[-1] = Amount(a.n * v.n, a.money or v.money, a.unit or v.unit)
        else:
            if v.n == 0 or (v.money and not a.money) or (v.unit and v.unit != a.unit):
                no(text)
            both = v.money or v.unit
            left[-1] = Amount(a.n / v.n, a.money and not both, "" if both else a.unit)
    total = left[0]
    for s, v in zip(adds, left[1:]):
        total = Amount(total.n + (v.n if s == "+" else -v.n), *alike(total, v))
    return total if total.n >= 0 else no("less than nothing")


def between(a, b, unit):
    """How long from a to b. Days count both ends. Whole months and years are given only if counting the last day too would not change them."""
    if a.whole_month != b.whole_month or a.year != b.year:
        no("two dates of a different kind")
    end = b.day
    if end < a.day and not a.year:
        end = same_day(end.year + 1, end.month, end.day)
    if end < a.day:
        no("the second date is before the first")
    if unit == "day":
        return Amount((end - a.day).days + 1, unit="day") if not a.whole_month else no("days between whole months")
    if unit not in ("month", "year"):
        no("only days, months or years")
    def whole(last):
        n = (last.year - a.day.year) * 12 + last.month - a.day.month
        n -= last < moved(a, n, "month")[0].day
        return n // (12 if unit == "year" else 1)
    n = whole(end)
    return Amount(n, unit=unit) if a.whole_month or n == whole(end + timedelta(days=1)) else no("whole months could be counted in two ways")


def converted(amount, unit):
    sizes = ({"hour": 1, "day": 24, "week": 168}, {"month": 1, "year": 12})
    for s in sizes:
        if amount.unit in s and unit in s:
            n = amount.n * s[amount.unit] / s[unit]
            return Amount(n, unit=unit) if n.denominator == 1 else no("does not come out whole")
    no("these two units do not fit")


def side(text, base):
    """(the value, the date it starts from, +1 or -1 for later or earlier), the last two for a sum with a date only."""
    text = " ".join(text.split())
    if value := read_when(text, base) or read_amount(text):
        return value, None, 0
    if m := re.fullmatch(r"(smaller|larger|earlier|later) of (.+) and (.+)", text):
        a, b = side(m[2], base)[0], side(m[3], base)[0]
        if type(a) is not type(b) or isinstance(a, When) != (m[1] in ("earlier", "later")):
            no(text)
        first = order(a, b) <= 0
        return (a if first == (m[1] in ("smaller", "earlier")) else b), None, 0
    if m := re.fullmatch(r"majority of (\S+)", text):
        n = read_amount(m[1]) or no(text)
        return (Amount(floor(n.n / 2) + 1) if n.n.denominator == 1 and not n.money else no(text)), None, 0
    if m := re.fullmatch(r"(at least |at most )?(?:(\d+)/(\d+)|(\d+(?:\.\d+)?)%) of (.+)", text):
        n = read_amount(m[5]) or no(text)
        if m[3] and not int(m[3]):
            no(text)
        part = n.n * (Fraction(int(m[2]), int(m[3])) if m[2] else Fraction(m[4]) / 100)
        return Amount({"at least ": ceil, "at most ": floor}.get(m[1], Fraction)(part), n.money, n.unit), None, 0
    if m := re.fullmatch(rf"(.+) to (.+?)(?: in {UNIT})?", text):
        a, b = read_when(m[1], base), read_when(m[2], base)
        return (between(a, b, m[3] or ("month" if a.whole_month else "day")) if a and b else no(text)), None, 0
    if m := re.fullmatch(rf"(.+) in {UNIT}", text):
        return converted(read_amount(m[1]) or no(text), m[2]), None, 0
    if m := re.fullmatch(rf"(.+?) for (\d+ {UNIT}(?: \+ \d+ {UNIT})*)", text):
        start, periods = read_when(m[1], base), [p.split() for p in m[2].split(" + ")]
        if not start or start.whole_month or len({u.rstrip("s") for _, u in periods}) > 1 or not (n := sum(int(k) for k, _ in periods)):
            no(text)
        new, cut = moved(start, n, periods[0][1].rstrip("s"))
        return new.like(new.day - timedelta(days=not cut)), start, 1
    parts = re.split(r" ([-+−]) ", text)
    if start := read_when(parts[0], base):
        signs, new = {"+": 1, "-": -1, "−": -1}, start
        for s, p in zip(parts[1::2], parts[2::2]):
            n = read_amount(p)
            if not n or not n.unit or n.n.denominator != 1:
                no(text)
            new = moved(new, signs[s] * int(n.n), n.unit)[0]
        if len({signs[s] for s in parts[1::2]}) != 1:
            no(text)
        return new, start, signs[parts[1]]
    return reckon(text), None, 0


def order(a, b):
    """-1, 0 or 1."""
    if isinstance(a, When) != isinstance(b, When):
        no("a date and a number")
    if isinstance(a, Amount):
        alike(a, b)
        return (a.n > b.n) - (a.n < b.n)
    if a.whole_month != b.whole_month or a.year != b.year:
        no("two dates of a different kind")
    if not a.year and abs((a.day - b.day).days) > HALF_YEAR:
        no("the year is not clear")
    return (a.day > b.day) - (a.day < b.day)


def near(when, start, way):
    """A date without a year that is held against a sum: its first time on or after the day the sum starts from, or its last time before it."""
    year = start.day.year
    found = [when.like(same_day(y, when.day.month, when.day.day)) for y in (year - 1, year, year + 1)]
    return min((w for w in found if w.day >= start.day), key=lambda w: w.day) if way > 0 else max((w for w in found if w.day <= start.day), key=lambda w: w.day)


def compared(left, right, base):
    (a, start_a, way_a), (b, start_b, way_b) = side(left, base), side(right, base)
    if isinstance(a, When) and isinstance(b, When) and not a.year and not b.year and bool(start_a) != bool(start_b):
        a, b = (near(a, start_b, way_b), b) if start_b else (a, near(b, start_a, way_a))
        if a.whole_month != b.whole_month:
            no("two dates of a different kind")
        way = (a.day > b.day) - (a.day < b.day)
    else:
        way = order(a, b)
    return (("earlier than", "the same as", "later than") if isinstance(a, When) else ("less than", "equal to", "more than"))[way + 1]


def work_out(text):
    """The result as it is shown, or Unreadable."""
    text = " ".join(text.split())
    def once(base):
        two = text.split(" vs ")
        if len(two) > 2:
            no(text)
        return compared(*two, base) if len(two) == 2 else str(side(text, base)[0])
    try:
        results = {once(base) for base in BASES}
    except (OverflowError, ZeroDivisionError):
        no(text)
    return results.pop() if len(results) == 1 else no(f"{text}: it depends on the year")


# ---- Where the numbers of a sum come from
ONES = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
SMALL = {**{w: n for n, w in enumerate(ONES, 1)}, **{w: 10 * n for n, w in enumerate(TENS, 2)},
         **{f"{t}{s}{o}": 10 * n + k for n, t in enumerate(TENS, 2) for k, o in enumerate(ONES[:9], 1) for s in "- "}}
SPELLED = "(" + "|".join(sorted(SMALL, key=len, reverse=True)) + ")"


def plain(text):
    """Numbers, dates and shares in one way of writing: 'two-thirds' is 2/3, '31st March' and 'March 31' are 31 march, 'N5,000.00' is 5000."""
    text = re.sub(r"(?<=\d),\s?(?=\d{3}(?!\d))", "", " ".join(text.lower().split()))
    text = re.sub(r"(?<=\d)\.00\b", "", text)
    text = re.sub(rf"\b{SPELLED} hundred(?: and {SPELLED})?\b", lambda m: str(100 * SMALL[m[1]] + SMALL.get(m[2], 0)), text)
    text = re.sub(rf"\b{SPELLED}\b", lambda m: str(SMALL[m[1]]), text)
    text = re.sub(r"(\d)(?:st|nd|rd|th)\b", r"\1", text)
    text = re.sub(r"\b(\d+)[ -](third|quarter|fifth)s?\b", lambda m: f"{m[1]}/{dict(third=3, quarter=4, fifth=5)[m[2]]}", text)
    text = re.sub(r"\bhalf\b", "1/2", text)
    text = re.sub(r"(\d) ?(?:percent|per cent|%)(?: ?\(\d+%\))?", r"\1%", text)
    months = "|".join(MONTHS).lower()
    text = re.sub(rf"\b(\d{{1,2}}) (?:day )?of ({months})\b", r"\1 \2", text)
    text = re.sub(rf"\b(\d{{1,2}})( ?(?:to|and|or|-|–) ?)(\d{{1,2}}) ({months})\b", r"\1 \4\2\3 \4", text)        # from 14 to 30 September
    return re.sub(rf"\b({months}) (\d{{1,2}})\b(?! ({months}))", r"\2 \1 \1", text)


def numbers_in(text):
    """Every number of a text: in 'N5,000.00' it is 5000, in 'four weeks' it is 4."""
    return set(re.findall(r"\d+(?:\.\d+)?", plain(text)))


SHARING = r"\b(shar(e|es|ed|ing)|split|equal|equally|divided?)\b"
PEOPLE = r"(us|them|you|people|persons?|staff|members?|colleagues?|friends|occupants?|tenants?|workers?|officers?|lecturers?)"


def follows(share, known):
    """Whether a share that is not written in the text still follows from it: a quarter if four people share, a half if a plain majority is asked for."""
    if share == "1/2" and re.search(r"(?<!\d/\d )(?<!\d% )\bmajority\b(?! of (?:at least |not less than )?\d+[/%])", known):
        return True
    n = re.fullmatch(r"1/(\d+)", share)
    return bool(n and int(n[1]) > 1 and re.search(SHARING, known)
                and re.search(rf"(?<![\d./(]){n[1]} (?:of )?(?:(?!of\b)[a-z]+ )?{PEOPLE}\b|\b(?:we are|there are|shared (?:by|between|among)) {n[1]}\b(?![\d/%]|\.\d| (?:hour|day|week|month|year))", known))


def unknown(text, known):
    """What a sum uses that stands neither in the question nor in a rule nor in an earlier result. known: all of these, as plain() gives them.
    One gap: the month of May on its own always passes, because "may" stands in most rules."""
    left, out = plain(text), []
    def take(pattern, there):
        nonlocal left
        for m in re.finditer(pattern, left):
            if not there(m):
                out.append(m[0].strip())
        left = re.sub(pattern, " ", left)
    has = lambda pattern: re.search(pattern, known) is not None
    months = "|".join(MONTHS).lower()
    take(rf"\b(?:(\d{{1,2}}) )?({months})(?: (\d{{4}}))?\b", lambda m: has(rf"(?<!\d){m[1]} {m[2]}\b" if m[1] else rf"\b{m[2]}\b") and (not m[3] or has(rf"(?<!\d){m[3]}(?!\d)")))
    same = {"1/2": "50%", "50%": "1/2", "1/4": "25%", "25%": "1/4"}
    take(r"(?<![\d/])(\d+/\d+|\d+(?:\.\d+)?%)", lambda m: any(has(rf"(?<![\d/.]){re.escape(s)}") for s in (m[1], same.get(m[1], m[1]))) or follows(m[1], known))
    take(r"\bmajority\b", lambda m: has(r"\bmajority\b|\bmore than 1/2\b"))
    left = re.sub(r"\bin (hour|day|week|month|year)s?\b", " ", left)
    take(r"(?<![\d.])n?(\d+(?:\.\d+)?) (hour|day|week|month|year)s?\b", lambda m: has(rf"(?<![\d.]){re.escape(m[1])}\b(?!\.\d)[^.;?!]{{0,60}}?\b{m[2]}s?\b"))
    take(r"(?<![\d.])n?(\d+(?:\.\d+)?)", lambda m: has(rf"(?<![\d.]){re.escape(m[1])}(?![\d]|\.\d)"))
    return out



COUNTED = r"\btwo (?:different |other |separate )?(?=(?:answers|cases|conditions|deadlines|documents|examples|kinds|options|parts|periods|rules|sections|steps|universities|ways)\b)"
LENGTHS = "hour|day|week|month|year"
REFERENCE = r"\b(?:section|sections|page|pages|paragraph|schedule|appendix|table|form|contiss|conuass|level)\s+[\w.()/]*\d[\w.()/]*"


def has_figure(text):
    """Whether a question holds a date or a number that may have to be compared with a rule. "One of us", "may" and "section 4" do not count."""
    left = re.sub(rf"(?<![\d.])1\b(?! (?:{LENGTHS})s?\b)(?![\d/%]|\.\d)", " ", re.sub(REFERENCE, " ", plain(text)))
    return re.search(r"\d|\b(?:" + "|".join(m.lower() for m in MONTHS if m != "May") + r")\b", left) is not None


def worked_out(text, given):
    """The figures in an explanation that stand neither in the rules nor in the question: Reader worked them out, or made them up. Dates, periods and shares are
    looked for whole: "3 August" is not given because a 3 and an August stand somewhere. Not counted: the word "one", "may", "two examples" and the like, and numbers of sections.
    What it cannot see: a figure that happens to stand in a rule too, and a wrong yes or no without a figure."""
    spoken = lambda t: re.sub(r"\b(\d+) ?(?:-|\+)? ?(?:yrs?|year)\b\.?", r"\1 years", plain(t))
    left, known, out = re.sub(REFERENCE, " ", spoken(re.sub(COUNTED, " ", text, flags=re.I))), spoken(given), []
    has = lambda pattern: re.search(pattern, known) is not None
    def take(pattern, there):
        nonlocal left
        out.extend(m[0].strip() for m in re.finditer(pattern, left) if not there(m))
        left = re.sub(pattern, " ", left)
    months = "|".join(MONTHS).lower()
    day = lambda m: has(rf"(?<!\d){m[1]} {m[2]}\b") if m[1] else m[2] == "may" or has(rf"\b{m[2]}\b")
    take(rf"\b(?:(\d{{1,2}}) )?({months})(?:,? (\d{{4}}))?\b", lambda m: day(m) and (not m[3] or has(rf"\b{m[2]}\b[^.;?!\d]{{0,25}}{m[3]}(?!\d)")))
    take(rf"(?<![\d.])\d+ (?:{LENGTHS})s? (?:short|left|late|early|over|overdue|remain\w*|to go|too \w+)\b|(?<![\d.])\d+ more (?:{LENGTHS})s?\b", lambda m: has(rf"(?<![\d.]){m[0]}\b"))
    share = {"1/2": "50%", "50%": "1/2", "1/4": "25%", "25%": "1/4"}
    take(r"(?<![\d/])\d+/\d+(?![\d/])", lambda m: has(rf"(?<![\d/.]){re.escape(m[0])}") or m[0] in share and has(share[m[0]]) or follows(m[0], known))
    number = lambda n: has(rf"(?<![\d.]){re.escape(n)}(?!\d|\.\d)")
    take(rf"(?<![\d.])(\d+(?:\.\d+)?)[ -](?:further |full |whole |working |consecutive |calendar )?({LENGTHS})s?\b",
         lambda m: number(m[1]) and (has(rf"(?<![\d.]){re.escape(m[1])}\b(?!\.\d)[^.;?!]{{0,60}}?\b{m[2]}s?\b") or has(rf"\b{m[2]}s?\b[^.;?!]{{0,40}}?(?<![\d.]){re.escape(m[1])}\b")))
    take(r"(?<![\d.])n?(\d+(?:\.\d+)?)%?", lambda m: m[1] == "1" or number(m[1]))
    return list(dict.fromkeys(out))


# ---- In Reader's answer
def worked(text, known):
    if missing := unknown(text, known):
        no(f"{text}: not in the question or the rules: {', '.join(missing)}")
    return work_out(text)


def write_answer(go_on, sources):
    """Let Reader write, and do its sums on the way. go_on(so far) gives what comes next and stops after the "=" of a sum.
    sources: the question and the rules shown, as one text."""
    known, text = plain(sources), ""
    for _ in range(MOST + 1):
        text += go_on(text)
        m = OPEN.search(text)
        if not m:
            return text
        result = worked(m[1], known)
        known, text = f"{known} | {plain(result)}", f"{text.rstrip()} {result}}}"
    no("too many sums")


def settle(text, sources):
    """(the answer as staff see it, the results). Every sum is done again here, so a result that Reader wrote itself cannot slip through."""
    known, results = plain(sources), []
    def one(m):
        nonlocal known
        result = worked(m[1], known)
        if m[2].strip() != result:
            no(f"{m[0]}: the result is {result}")
        known = f"{known} | {plain(result)}"
        results.append(result)
        return result
    shown = SUM.sub(one, text)
    return (shown, results) if "{" not in shown and "}" not in shown else no("a sum that was not finished")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        print(work_out(sys.argv[1]))
    except Unreadable as e:
        sys.exit(f"Not worked out: {e}")
