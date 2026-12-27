"""The question checker and page, on invented rules (not from ATBU or any real university)."""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from check_questions import numbers, problems, read_held_out
from question_page import build, stamp


def clause(i, text, group="senior", off_page=False):
    return {"id": i, "text": text, "lead_in": "", "staff_group": group, "off_page": off_page, "kind": "clause",
            "section": i, "page_start": 1}


CLAUSES = {c["id"]: c for c in (
    clause("s:1.A", "Staff shall be granted a reading day of six (6) hours in every calendar quarter."),
    clause("s:2.A", "The boat allowance is N50, 000.00 for each crossing."),
    clause("s:3.A", "Cut off", off_page=True))}
HELD = read_held_out("# note\ns 2\\..*\n")
COUNTS = {"fact": 1, "held_out": 1, "not_covered": 1}
GOOD = [
    {"id": "fact-01", "type": "fact", "staff_group": "senior", "questions": ["How long is a reading day?"],
     "answers": ["6 hours."], "key_facts": ["6|six"], "clauses": ["s:1.A"], "worked_out": [], "checked_by_owner": False},
    {"id": "held_out-01", "type": "held_out", "staff_group": "senior", "questions": ["What do I get for a crossing?"],
     "answers": ["N50,000."], "key_facts": ["50,000"], "clauses": ["s:2.A"], "worked_out": [], "checked_by_owner": False},
    {"id": "not_covered-01", "type": "not_covered", "staff_group": "both", "questions": ["Can I bring a camel?"],
     "answers": ["The rules do not mention camels."], "key_facts": [], "clauses": [], "searched": ["camel"],
     "worked_out": [], "checked_by_owner": False}]


def test_a_good_draft_has_no_problems():
    assert problems(GOOD, CLAUSES, HELD, COUNTS) == []


@pytest.mark.parametrize("which, change, expected", [
    (0, {"answers": ["8 hours, or six."]}, "numbers not in the clause: ['8']"),
    (0, {"clauses": ["s:9.Z"]}, "no such clause"),
    (0, {"clauses": ["s:2.A"], "answers": ["6"]}, "kept out of training"),
    (0, {"clauses": ["s:3.A"]}, "cut off at the page edge"),
    (0, {"staff_group": "both"}, "is for both staff"),
    (0, {"questions": ["May staff shall be granted a reading day of what?"]}, "copies the clause"),
    (0, {"key_facts": ["seven"]}, "key fact missing"),
    (1, {"questions": ["How long is a reading day?"]}, "asked twice"),
    (2, {"clauses": ["s:1.A"]}, "without a clause"),
])
def test_each_mistake_is_caught(which, change, expected):
    draft = copy.deepcopy(GOOD)
    draft[which].update(change)
    assert any(expected in p for p in problems(draft, CLAUSES, HELD, COUNTS))


def test_a_missing_question_is_caught():
    assert "held_out: 0 questions, the plan says 1" in problems(GOOD[:1] + GOOD[2:], CLAUSES, HELD, COUNTS)


def test_numbers_are_read_the_same_way_however_they_are_written():
    assert numbers("N50, 000.00 in six months") == numbers("N50,000 in 6 months") == {"50000", "6"}


def test_page_shows_the_words_an_item_depends_on():
    rules = copy.deepcopy(CLAUSES)
    rules["s:1.A"]["lead_in"] = "For ferry crews only:"
    assert "For ferry crews only:" in build(GOOD, rules) and "Comes under" not in build(GOOD, CLAUSES)


def test_page_shows_the_rule_and_its_stamp_follows_the_wording():
    page = build(GOOD, CLAUSES)
    assert "a reading day of" in page and "Found nowhere" in page and stamp(GOOD) in page
    changed = copy.deepcopy(GOOD)
    changed[0]["checked_by_owner"] = True
    assert stamp(changed) == stamp(GOOD)
    changed[0]["answers"] = ["7 hours."]
    assert stamp(changed) != stamp(GOOD)


def test_other_rules_that_say_the_same_must_exist_and_be_kept_out_too():
    draft = copy.deepcopy(GOOD)
    draft[1]["also"] = ["s:1.A"]
    assert any("kept out of training" in p for p in problems(draft, CLAUSES, HELD, COUNTS))
    draft[1]["also"] = ["s:7.Q"]
    assert any("no such clause" in p for p in problems(draft, CLAUSES, HELD, COUNTS))


def test_training_is_kept_away_from_both_tests(tmp_path, monkeypatch):
    import check_questions
    made = {"first": (["q1"], {}, read_held_out("s 1\\..*")), "second": (["q2"], {}, read_held_out("s 2\\..*"))}
    monkeypatch.setattr(check_questions, "TESTS", {t: (tmp_path / t, COUNTS) for t in made})
    monkeypatch.setattr(check_questions, "load", made.get)
    for t in made:
        (tmp_path / t).mkdir()
        (tmp_path / t / "test_questions.jsonl").touch()
    questions, held_out = check_questions.off_limits()
    assert questions == ["q1", "q2"] and held_out("s:1.A") and held_out("s:2.A") and not held_out("s:3.A")
