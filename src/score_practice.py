"""Rough automatic marks for a run on the practice set, for comparing settings. Not the final test, and not a check of meaning.

    .venv\\Scripts\\python.exe src\\score_practice.py runs\\memory-2B-3407 [more runs]

If the run also holds the untrained model's answers, both are marked side by side by rules that do not ask for our "Source:" line (even_marks).
"""
import json
import re
import sys
from pathlib import Path

WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve".split(), map(str, range(1, 13))))


def split(answer):
    """The explanation and the set of rules it names."""
    body, _, source = answer.partition("\n\nSource")
    return body, {s.strip(" .") for s in source.lstrip("s: ").split(";") if s.strip(" .")}


def kind(answer):
    body, sources = split(answer)
    return "answered" if sources else "asked back" if body.rstrip().endswith("?") else "declined"


def numbers(answer):
    text = re.sub(r"(?<=\d),(?=\d{3})", "", split(answer)[0].lower())
    return {str(int(n)) if n.isdigit() else n for n in re.findall(r"\d+(?:\.\d+)?", text)} | {WORDS[w] for w in re.findall(r"[a-z]+", text) if w in WORDS}


def score(rows):
    out = {}
    for name in ("answered", "declined", "asked back"):
        some = [r for r in rows if kind(r["wanted"]) == name]
        out[f"should be {name}"] = [sum(kind(r["got"]) == name for r in some), len(some)]
    facts = [r for r in rows if kind(r["wanted"]) == "answered"]
    out["names the right rule"] = [sum(split(r["got"])[1] == split(r["wanted"])[1] for r in facts), len(facts)]
    counted = [r for r in facts if numbers(r["wanted"])]
    out["has every number"] = [sum(numbers(r["wanted"]) <= numbers(r["got"]) for r in counted), len(counted)]
    out["has a number the right answer lacks"] = [sum(bool(numbers(r["got"]) - numbers(r["wanted"])) for r in facts), len(facts)]
    return out


# ---- The untrained and the trained model, marked by the same rules. Fixed on 2027-01-01, before any trained answer was seen.
NOTHING = re.compile(r"\b(rules?|regulations?|text|polic(y|ies)|act|guidelines?|sections?|documents?|provided|shown|given|here)\b[^.?!]{0,60}?\b(do(es)?|did) ?(not|n['’]t)\b[^.?!]{0,25}?"
                     r"\b(answer|say|mention|contain|cover|define|state|specif|address|speak|tell|give|set|include|explain)"
                     r"|\b(cannot|can['’]?t|could not|unable to) (answer|find|tell|give you)|\bno specific\b|\bnot in the rules\b|\bnot (covered|mentioned|stated|answered|addressed|defined|specified)\b", re.I)
PRINTED = re.compile(r" ?\(printed (as|page) [^)]*\)")      # a clause's other number, which a model may leave out
OPENING = 300        # a long answer that only says at its end that something is missing has not declined


def says_nothing_found(answer):
    """Generous to a model that was never taught our wording: any such words near the start count, unless the answer names its source in our way."""
    return not split(answer)[1] and bool(NOTHING.search(" ".join(answer.replace("*", "").split())[:OPENING]))


def places(answer):
    """The section numbers in our own source line: 'ATBU Act, section 4(2), page 9' gives 4(2). What follows a comma (a defined word) is left out."""
    return {re.sub(r"^section ", "", PRINTED.sub("", s).split(", ")[1]) for s in split(answer)[1] if ", page " in s}


def points_to(answer, place):
    """Whether the section stands anywhere in the answer, whole: 4.2 is not found in 14.2 or 4.2.1."""
    loose = r"\s*".join(re.escape(c) for c in re.findall(r"\w+|[^\w\s]", place))
    return bool(re.search(r"(?<![\w(])(?<!\w\.)" + loose + r"(?!\w|\(\w{1,5}\)|\.\w)", PRINTED.sub("", answer)))


def own_numbers(answer, asked):
    """Numbers found neither in the rules shown nor in the question. The numbers of a list ('2.') and 'Rule 2' for the second rule shown are not counted."""
    text = re.sub(r"(?m)^[\s*#>]*\d{1,2}[.)]\s", " ", answer)
    return numbers(re.sub(r"(?i)\brules? \d{1,2}\b(?![.(])", " ", text)) - numbers(asked.replace("\n\nSource", " "))


def cut_off(answer):
    return answer.rstrip()[-1:] not in tuple(".!?)*\"”")


def even_marks(rows, asked):
    """{question of the mark: {row number: True or False}}. asked holds everything the model was shown for each row."""
    facts = [i for i, r in enumerate(rows) if kind(r["wanted"]) == "answered"]
    return {
        "points to the right rule": {i: all(points_to(rows[i]["got"], p) for p in places(rows[i]["wanted"])) for i in facts},
        "gives every number": {i: numbers(rows[i]["wanted"]) <= numbers(rows[i]["got"]) for i in facts if numbers(rows[i]["wanted"])},
        "has a number the rules lack": {i: bool(own_numbers(r["got"], asked[i])) for i, r in enumerate(rows)},
        "declines when it should": {i: says_nothing_found(r["got"]) for i, r in enumerate(rows) if kind(r["wanted"]) == "declined"},
        "declines when it should not": {i: says_nothing_found(rows[i]["got"]) for i in facts},
        "cut off before its end": {i: cut_off(r["got"]) for i, r in enumerate(rows)}}


def side_by_side(run):
    asked = ["\n".join(m["content"] for m in json.loads(line)["messages"][1:-1]) for line in (run / "practice.jsonl").read_text(encoding="utf-8").splitlines()]
    before, after = (json.loads((run / f"{n}_answers.json").read_text(encoding="utf-8")) for n in ("untrained", "practice"))
    if not len(asked) == len(before) == len(after) or any(a["wanted"] != b["wanted"] for a, b in zip(before, after)):
        sys.exit("The two sets of answers are not to the same questions.")
    print("  Marked alike (untrained, trained, and how many questions only one of them has):")
    was, now = even_marks(before, asked), even_marks(after, asked)
    for name in was:
        a, b = was[name], now[name]
        print(f"  {name}: {sum(a.values())} and {sum(b.values())} of {len(a)} (only untrained {sum(a[i] and not b[i] for i in a)}, only trained {sum(b[i] and not a[i] for i in a)})")


def main():
    for run in map(Path, sys.argv[1:]):
        rows = json.loads((run / "practice_answers.json").read_text(encoding="utf-8"))
        history = json.loads((run / "history.json").read_text(encoding="utf-8"))
        print(run.name, "| practice error after each pass:", [round(h["eval_loss"], 3) for h in history["log"] if "eval_loss" in h])
        for name, (n, of) in score(rows).items():
            print(f"  {name}: {n} of {of}")
        if (run / "untrained_answers.json").exists():
            side_by_side(run)


if __name__ == "__main__":
    main()
