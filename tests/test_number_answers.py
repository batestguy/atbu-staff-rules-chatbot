"""The blind sheet of the models' answers, on invented questions."""
import json

import pytest

from check_questions import ROOT
from number_answers import count, sheet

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


def test_the_answering_notebook_asks_exactly_as_the_training_notebook_does():
    code = lambda name: "".join("".join(c["source"]) for c in json.loads((ROOT / "notebooks" / f"{name}.ipynb").read_text(encoding="utf-8"))["cells"] if c["cell_type"] == "code")
    part = lambda text, a, b: text[text.index(a):text.index(b, text.index(a))]
    for a, b in (("def prompt_for", "\n\n\ndef "), ("def answer_plain", "\n\n\n"), ("model, processor =", "BF16"), ("%%capture", "from unsloth")):
        assert part(code("train"), a, b) == part(code("answer") + "\n\n\n", a, b)
