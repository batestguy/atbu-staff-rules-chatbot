"""Dealing and marking the sheets for the number examples, on invented questions."""
from judge_numbers import SHEETS, deal, verdicts
from judge_training import sheets
from test_training import GOOD, RULES


def made(n):
    return {**GOOD, "questions": [f"May I read book {n}?"]}


def test_every_example_is_on_one_sheet_and_never_with_its_spoiled_copy():
    planted = [{"of": f"May I read book {n}?", "what": "slip", "example": made(n)} for n in range(9)]
    out = sheets(*deal([made(n) for n in range(30)], planted), {i: {"section_title": "", **c} for i, c in RULES.items()})
    assert set(out) == set(SHEETS)
    for _, key in out.values():
        real, spoiled = {k["question"] for k in key.values() if "question" in k}, {k["of"] for k in key.values() if "of" in k}
        assert len(real) == 10 and len(spoiled) == 3 and not real & spoiled


def test_either_judge_can_take_an_example_out_and_a_careless_judge_does_not_count():
    key = {**{str(n): {"of": f"{n}?", "planted": "x"} for n in range(1, 21)}, "21": {"question": "A?"}, "22": {"question": "B?"}}
    careful = {**{str(n): "wrong: x" for n in range(1, 21)}, "21": "right", "22": "wrong: six, not five"}
    careless = {**careful, "1": "right", "2": "right", "22": "right"}
    dropped, report = verdicts({"1": key}, {("1", "a"): careful, ("1", "b"): careless})
    assert dropped == {"B?": {"a": "wrong: six, not five"}}
    assert [r["counted"] for r in report] == [True, False]
