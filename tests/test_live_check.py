"""The marking of the live questions, with invented ones."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import live_check as lc
from steps import HIDDEN, NOT_COVERED

ROWS = [{"n": n, "sort": "no", "needed": [f"r{n}"], "question": f"Does boat {n} leave?", "right": f"No. Boat {n} stays.", "spoiled": f"Yes. Boat {n} leaves at noon."} for n in range(60)]


def said(n, explanation="", note=""):
    return {"n": n, "turns": [f"Does boat {n} leave?"], "rules": ["r1", "r2"], "ask": "", "explanation": explanation, "note": note}


ANSWERS = {n: said(n, f"Yes, it does. Boat {n} needs a captain.\n\nSource: Boat book, section {n}, page 1.") for n in range(60)}


def test_what_staff_saw():
    assert [lc.kind_of(said(0, t, note)) for t, note in (("Yes. It does.", ""), ("No, it stays.", ""), ("Boats leave at noon.", ""), ("", NOT_COVERED), ("", HIDDEN))] == ["yes", "no", "plain", "declined", "hidden"]
    assert lc.seen(ANSWERS[3]) == {"system": "Yes, it does. Boat 3 needs a captain.", "without": "Boat 3 needs a captain."}
    assert lc.seen(said(0, "", HIDDEN)) == {} and "system" in lc.seen(said(0, "", NOT_COVERED))


def test_the_sheets_hold_everything_once_and_tell_nothing():
    made = lc.sheets(ROWS, ANSWERS, " ".join)
    assert sorted(k["n"] for _, key in made for k in key.values() if "system" in k["who"]) == list(range(60))
    for text, key in made:
        who = [w for k in key.values() for w in k["who"]]
        assert who.count("spoiled") == 20 and who.count("ours") == 8 and who.count("system") == 30 and text.count("ANSWER ") == len(key)
        assert not any(word in text for word in ("spoiled", "ours", "system", "Source:"))
    assert made == lc.sheets(ROWS, ANSWERS, " ".join)


def test_right_and_wrong_need_both():
    assert [lc.settled(p) for p in (("right", "right"), ("wrong", "wrong"), ("right", "wrong"), ("incomplete", "wrong"), ("right", "incomplete"))] == ["right", "wrong", "doubtful", "doubtful", "incomplete"]


def test_the_advice_follows_the_rule():
    assert lc.advice(40, 3, 0) == "keep" and lc.advice(40, 4, 2) == "leave out" and lc.advice(40, 4, 3) == "look for another remedy" and lc.advice(0, 0, 0) == "keep"


def test_every_answer_needs_a_verdict():
    key = {"1": {"n": 0, "who": ["system", "ours"]}, "2": {"n": 1, "who": ["spoiled"]}}
    assert lc.both(key, {"1": "right", "2": "wrong: no such rule"}, {"1": "incomplete", "2": "wrong"}) == {"system": {0: ("right", "incomplete")}, "ours": {0: ("right", "incomplete")}, "spoiled": {1: ("wrong", "wrong")}}
    for bad in ({"1": "right"}, {"1": "right", "2": "maybe"}):
        with pytest.raises(ValueError):
            lc.both(key, bad, bad)
