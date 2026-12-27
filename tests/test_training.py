"""The checker for training examples, on the invented rules from test_questions.py."""
import copy

import pytest

from test_questions import CLAUSES, HELD
from check_training import problems, read_test

RULES = copy.deepcopy(CLAUSES)
for c in RULES.values():
    c.update(chapter="1", doc_id="cos-senior-2017")
RULES["s:pay"] = {**RULES["s:1.A"], "id": "s:pay", "section": "App. IA(1)", "chapter": "App. IA"}
TEST = read_test([{"questions": ["How long is a reading day for ferry crews?"]}])
GOOD = {"kind": "fact", "staff_group": "senior", "clauses": ["s:1.A"], "questions": ["Do I get time off to read books?"],
        "answers": ["Yes, six hours each quarter."], "worked_out": []}


def test_a_good_example_passes():
    assert problems([GOOD], RULES, HELD, TEST) == []


@pytest.mark.parametrize("change, expected", [
    ({"answers": ["Yes, 8 hours."]}, "numbers not in the clause: ['8']"),
    ({"questions": ["Tell me how long is a reading day for me?"]}, "too close to a test question"),
    ({"questions": ["Ferry crews: a reading day is how long?"]}, "too close to a test question"),
    ({"clauses": ["s:2.A"]}, "cannot be used"),
    ({"clauses": ["s:3.A"]}, "cannot be used"),
    ({"clauses": ["s:pay"]}, "cannot be used"),
    ({"clauses": ["s:none"]}, "cannot be used"),
    ({"clauses": []}, "without a clause"),
    ({"staff_group": "both"}, "is for both staff"),
    ({"kind": "poem"}, "kind must be one of"),
    ({"answers": []}, "needs one answer"),
])
def test_each_mistake_is_caught(change, expected):
    assert any(expected in what for _, what in problems([{**GOOD, **change}], RULES, HELD, TEST))


def test_repeats_are_caught_and_test_questions_are_never_printed():
    found = problems([GOOD, GOOD, {**GOOD, "questions": ["How long is a reading day for ferry crews?"]}], RULES, HELD, TEST)
    assert (2, "same question as an earlier line") in found and "ferry" not in str(found)


def test_both_models_learn_the_same_answers_and_only_the_reader_sees_rules():
    from build_training import build
    records = [{**GOOD, "questions": [f"May I read book {n}?"]} for n in range(20)]
    records.append({"kind": "not_covered", "staff_group": "both", "clauses": [], "questions": ["Is there a pool?"],
                    "answers": ["The rules do not mention a pool. They only cover boats."]})
    rules = {k: {**c, "chapter": k} for k, c in RULES.items() if k != "s:pay"}
    rules["s:5.A"] = {**rules["s:1.A"], "id": "s:5.A", "chapter": "5", "text": "Umbrellas go in the rack."}
    rules["s:6.A"] = {**rules["s:1.A"], "id": "s:6.A", "chapter": "6", "text": "Bells ring at noon."}
    sets = build(records, rules, HELD, practice=4)
    assert len(sets["memory_practice"]) == 4 and len(sets["memory_train"]) == 17
    memory = [m for part in ("practice", "train") for m in sets[f"memory_{part}"]]
    reader = [m for part in ("practice", "train") for m in sets[f"reader_{part}"]]
    assert all("RULES" not in m[1]["content"] for m in memory) and all(m[1]["content"].startswith("RULES") for m in reader)
    assert any(m[-1]["content"] == "Yes, six hours each quarter.\n\nSource: Senior staff rules, section s:1.A, page 1." for m in memory)
    pool = [m for m in reader if "pool" in m[1]["content"]]
    assert pool[0][-1]["content"] == "The rules do not mention a pool."
    assert "boat allowance" not in str(reader)          # kept out of training, so never shown either
    wrong = [m for m in reader if "Source" not in m[-1]["content"] and "pool" not in m[1]["content"]]
    assert wrong and all("reading day" not in m[1]["content"] for m in wrong)


def test_the_owner_sees_a_random_sample_and_more_than_five_wrong_fails():
    import sample_page
    from question_page import stamp
    records = [{**GOOD, "questions": [f"May I read book {n}?"]} for n in range(12)]
    chosen = sample_page.pick(records, 8)
    text = sample_page.page(chosen, RULES)
    assert "example_checks.json" in text and "Check 100 training examples" in text and text.count('"talk"') == 8
    marks = {q["id"]: {"result": "wrong" if n < 5 else "right"} for n, q in enumerate(chosen)}
    saved = {"stamp": stamp(chosen), "marks": marks}
    result = lambda some=chosen: sample_page.verdict(some, saved, text, RULES)
    assert result()[2] == "passed"
    marks[chosen[5]["id"]]["result"] = "wrong"
    assert result()[2].startswith("failed")
    del marks[chosen[6]["id"]]
    assert result()[1:] == ([chosen[6]["id"]], "not finished")
    changed = [{**chosen[0], "answers": ["No."]}] + chosen[1:]
    with pytest.raises(ValueError):
        result(changed)
    saved["stamp"] = "another page"
    with pytest.raises(ValueError):
        result()


def test_every_document_has_a_name_a_reader_can_look_up():
    from prompts import name
    place = {"page_start": 9}
    assert name({**place, "doc_id": "cos-junior-2017", "section": "App. II"}) == "Junior staff rules, section App. II, page 9"
    assert name({**place, "doc_id": "laws-establishment", "section": "First Schedule 3(2)"}) == "ATBU Act, First Schedule 3(2), page 9"
    assert name({**place, "doc_id": "policy-ict", "section": "2.1.1", "printed_page": 45}) == "ICT policy 2021-2025, section 2.1.1, page 9 (printed page 45)"
