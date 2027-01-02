"""The blind sheet of the models' answers, on invented questions."""
import json

import pytest

from check_questions import ROOT
from number_answers import SPOILED, count, halves, limits, sheet

RULES = {"May I dock?": ("A boat may dock for 3 days.", "Yes, 3 days."), "How long?": ("A boat is 9 feet.", "9 feet.")}
ANSWERS = {"old": {"May I dock?": "Yes, 3 days.\n\nSource: x.", "How long?": "8 feet."}, "new": {"May I dock?": "Yes,  3 days.", "How long?": "9 feet."}}


def test_the_sheet_does_not_name_a_model_and_the_marks_find_their_way_back():
    text, key = sheet(ANSWERS, {"How long?": "7 feet."}, RULES)
    assert "old" not in text and "new" not in text and "planted" not in text and "Source" not in text and len(key) == 4      # one answer is the same from both
    said = {n: "right" if k["models"] == ["new"] or len(k["models"]) == 2 else "wrong: short" for n, k in key.items()}
    by, caught, planted = count(key, said)
    assert by == {"old": {"May I dock?": "right", "How long?": "wrong"}, "new": {"May I dock?": "right", "How long?": "right"}}
    assert len(caught) == len(planted) == 1
    with pytest.raises(ValueError):
        count(key, {"1": "right"})


def test_an_answer_the_calculator_refused_is_on_no_sheet():
    text, key = sheet({"old": ANSWERS["old"], "new": {"How long?": "9 feet."}}, {}, RULES)
    assert sorted(k["question"] for k in key.values() if "new" in k["models"]) == ["How long?"] and len(key) == 3


def test_the_answering_notebook_asks_exactly_as_the_training_notebook_does():
    code = lambda name: "".join("".join(c["source"]) for c in json.loads((ROOT / "notebooks" / f"{name}.ipynb").read_text(encoding="utf-8"))["cells"] if c["cell_type"] == "code")
    part = lambda text, a, b: text[text.index(a):text.index(b, text.index(a))]
    for a, b in (("def prompt_for", "\n\n\ndef "), ("def answer_plain", "\n\n\n"), ("model, processor =", "BF16"), ("%%capture", "from unsloth")):
        assert part(code("train"), a, b) == part(code("answer") + "\n\n\n", a, b)
    for a, b in (("def ids(", "\n\n\n"), ("if SUMS:\n    from transformers", "def with_sums"), ("def with_sums", "\n\n\n"), ("def answer_all", "    return rows\n")):
        assert part(code("train"), a, b) == part(code("answer"), a, b)
    for name in ("train", "answer"):
        compile(part(code(name), "def ids(", "# The model as it comes" if name == "train" else "from peft"), name, "exec")


def test_both_sheets_hold_as_many_spoiled_answers_and_every_question_once():
    asked = [f"q{n}" for n in range(65)]
    older, new = {q: "no" for q in asked[40:50]}, {q: "never" for q in asked[:40]}
    two = halves(asked, older, new)
    assert sorted(two[0][0] + two[1][0]) == sorted(asked) and abs(len(two[0][0]) - len(two[1][0])) <= 1
    for mine, spoiled in two:
        assert len(spoiled) == SPOILED and set(spoiled) <= set(mine) and len(set(spoiled) & set(older)) == 5
    assert two == halves(asked, older, new)


def test_the_limits_are_those_of_the_plan():
    sort = {**{f"s{n}": "sum" for n in range(30)}, **{f"n{n}": "none" for n in range(10)}, **{f"t{n}": "table" for n in range(10)}, **{f"b{n}": "both" for n in range(15)}}
    some = lambda s, n, t, b: {q: int(q[1:]) < {"s": s, "n": n, "t": t, "b": b}[q[0]] for q in sort}
    held = lambda *new: [got >= needed for _, got, needed in limits({"old": some(15, 9, 9, 11), "older": some(12, 10, 9, 9), "new": some(*new)}, sort, "new")]
    assert held(21, 8, 9, 9) == [True] * 4 and held(20, 8, 9, 9) == [False, False, True, True]
    assert held(21, 7, 9, 8) == [True, True, False, False]
    assert [x[1:] for x in limits({"old": some(16, 9, 9, 11), "new": some(21, 9, 9, 11)}, sort, "new")][1] == (21, 22)
