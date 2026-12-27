"""The sheets for judging training examples, on invented rules."""
import pytest

from judge_training import score, sheets
from test_training import GOOD, RULES


def test_a_spoiled_copy_never_shares_a_sheet_with_its_original_and_the_sheet_does_not_tell():
    examples = {f: [{**GOOD, "questions": [f"May I read book {f}{n}?"]} for n in range(6)] for f in "de"}
    planted = {f: [{"of": f"May I read book {f}{n}?", "what": "secret slip", "example": {**GOOD, "questions": [f"May I read book {f}{n}?"], "answers": ["No."]}}
                   for n in range(2)] for f in "de"}
    out = sheets(examples, planted, {i: {"section_title": "", **c} for i, c in RULES.items()})
    for sheet, key in out.values():
        real, spoiled = {k["question"] for k in key.values() if "question" in k}, {k["of"] for k in key.values() if "of" in k}
        assert len(spoiled) == 2 and not real & spoiled and "secret slip" not in sheet and sheet.count("ITEM ") == len(key)
    assert sum("question" in k for _, key in out.values() for k in key.values()) == 12


def test_marks_are_read_and_a_missing_one_stops():
    key = {"1": {"question": "A?"}, "2": {"of": "B?", "planted": "x"}, "3": {"question": "C?"}}
    assert score(key, {"1": "right", "2": "wrong: no", "3": "wrong: six, not five"}) == (["2"], ["2"], {"C?": "wrong: six, not five"})
    for bad in ({"1": "right", "2": "right"}, {"1": "right", "2": "maybe", "3": "right"}):
        with pytest.raises(ValueError):
            score(key, bad)
