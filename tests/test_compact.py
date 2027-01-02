"""The compact version's limits, its parts and its notebook, on invented answers."""
import hashlib
import json

import pytest

from check_questions import ROOT
from compact import joined, keeps, limits, same_outcome, shown

RIGHT, NO = "A boat may dock for 3 days.\n\nSource: Harbour Rules, section 4.2, page 9.", "The rules do not say this."
ROWS = [{"wanted": RIGHT, "got": RIGHT}] * 206 + [{"wanted": NO, "got": NO}] * 39
ASKED = ["A boat may dock for 3 days."] * 245


def changed(n, got, first=0):
    return [{**r, "got": got} if first <= i < first + n else r for i, r in enumerate(ROWS)]


def test_the_limits_are_those_of_the_plan():
    slow = lambda rows: {i: rows[i]["got"] for i in range(0, 245, 5)}
    broken = lambda small, full=ROWS, cpu=None: [what for what, got, way, n in limits(full, small, slow(small) if cpu is None else cpu, ASKED) if not keeps([(what, got, way, n)])]
    assert broken(ROWS) == [] and keeps(limits(ROWS, ROWS, slow(ROWS), ASKED))
    other = "A boat may dock for 3 days.\n\nSource: Harbour Rules, section 5, page 9."
    assert broken(changed(6, other)) == [] and broken(changed(7, other)) == ["points to the right rule, against the full one"]
    assert broken(changed(39, other), changed(39, other)) == ["points to the right rule"]
    assert broken(changed(11, RIGHT, 206)) == [] and broken(changed(12, RIGHT, 206)) == ["declines when it should"]
    assert "declines when it should not" in broken(changed(9, NO)) and "declines when it should not" not in broken(changed(8, NO))
    seven = RIGHT.replace("days.", "days or 7.")
    assert broken(changed(8, seven)) == [] and broken(changed(9, seven)) == ["has a number the rules lack"]
    fewer = RIGHT.replace("3 days", "some days")
    assert broken(changed(4, fewer)) == [] and broken(changed(5, fewer)) == ["gives every number, against the full one"]
    assert broken(changed(3, RIGHT + " and then", 0)) == ["cut off before its end"]
    cpu = slow(ROWS)
    assert broken(ROWS, cpu={**cpu, 0: NO, 5: other, 10: NO}) == [] and broken(ROWS, cpu={**cpu, 0: NO, 5: other, 10: NO, 210: RIGHT}) == ["the processor names the same rules, or declines too"]


def test_the_same_outcome_is_the_same_rules_whatever_the_words():
    assert same_outcome(RIGHT, RIGHT.replace("may dock", "can stay")) and same_outcome(NO, "Nothing here says so.")
    assert not same_outcome(RIGHT, NO) and not same_outcome(RIGHT, RIGHT.replace("4.2", "4.3"))


def test_the_parts_become_the_file_only_if_it_is_whole(tmp_path):
    parts = [tmp_path / "a", tmp_path / "b"]
    parts[0].write_bytes(b"one "), parts[1].write_bytes(b"two")
    joined(parts, tmp_path / "whole", hashlib.sha256(b"one two").hexdigest())
    assert (tmp_path / "whole").read_bytes() == b"one two"
    with pytest.raises(ValueError):
        joined(parts[::-1], tmp_path / "other", hashlib.sha256(b"one two").hexdigest())
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a", "b", "whole"]


def test_what_staff_would_see_of_an_answer():
    from prompts import BOOK, name
    rule = {"doc_id": next(iter(BOOK)), "section": "4.2", "page_start": 9, "lead_in": "", "text": "A boat may dock for 3 days.", "kind": "clause"}
    called = name(rule)
    chat = [{"role": "system", "content": "-"}, {"role": "user", "content": f"RULES\n\n[{called}]\nA boat may dock for 3 days.\n\nQUESTION: How long may a boat dock?"}, {"role": "assistant", "content": "-"}]
    say = lambda body: {"got": f"{body}\n\nSource: {called}."}
    assert shown([say("A boat may dock for 3 days."), say("A boat may dock for 8 days."), {"got": NO}], [chat] * 3, {called: rule}) == ["whole", "hidden", "declined"]


def test_the_notebook_asks_and_makes_as_the_tested_ones_do():
    code = lambda n: "".join("".join(c["source"]) + "\n\n\n" for c in json.loads((ROOT / "notebooks" / f"{n}.ipynb").read_text(encoding="utf-8"))["cells"] if c["cell_type"] == "code")
    part = lambda text, a, b: text[text.index(a):text.index(b, text.index(a))]
    for a, b in (("def prompt_for", "\n\n\n"), ("def ids(", "\n\n\n"), ("def answer_plain", "\n\n\n"), ("model, processor =", "BF16"), ("%%capture", "from unsloth"), ("def once(", "\n\n\n"),
                 ("model = FastVisionModel.get_peft_model(", 'CONFIG["seed"])'), ("model.save_pretrained_gguf(", "\n"), ("https://github.com/ggml-org", '"'), ("hexdigest() == \"20bc", ",")):
        assert part(code("train"), a, b) == part(code("compact"), a, b), a
