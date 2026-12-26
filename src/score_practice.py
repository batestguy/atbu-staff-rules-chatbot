"""Rough automatic marks for a run on the practice set, for comparing settings. Not the final test, and not a check of meaning.

    .venv\\Scripts\\python.exe src\\score_practice.py runs\\memory-2B-3407 [more runs]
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


def main():
    for run in map(Path, sys.argv[1:]):
        rows = json.loads((run / "practice_answers.json").read_text(encoding="utf-8"))
        history = json.loads((run / "history.json").read_text(encoding="utf-8"))
        print(run.name, "| practice error after each pass:", [round(h["eval_loss"], 3) for h in history["log"] if "eval_loss" in h])
        for name, (n, of) in score(rows).items():
            print(f"  {name}: {n} of {of}")


if __name__ == "__main__":
    main()
