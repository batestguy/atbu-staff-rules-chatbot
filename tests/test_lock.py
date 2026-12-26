"""Recording the owner's marks and locking the test, on the invented rules from test_questions.py."""
import copy
import json

import pytest

from test_questions import CLAUSES, COUNTS, GOOD, HELD
import lock_questions
from check_questions import problems
from lock_questions import checksums, merge, verify, why_not_lock
from question_page import NOBODY, build, mark_of, stamp

IDS = [q["id"] for q in GOOD]


def saved(draft, **results):
    return {"stamp": stamp(draft), "marks": {i: {"result": results.get(i.split("-")[0], "right")} for i in IDS}}


def test_marks_are_recorded_and_checked_questions_leave_the_page():
    draft = copy.deepcopy(GOOD)
    marks = saved(draft, held_out="wrong")
    marks["marks"]["fact-01"]["note"] = "but see page 4"
    assert merge(draft, CLAUSES, marks) == (["held_out-01"], ["fact-01"], ["held_out-01"])
    page = build(draft, CLAUSES)
    assert "for a crossing" in page and "camel" not in page and "reading day" not in page


def test_a_partly_finished_file_then_a_later_one_both_go_in():
    draft = copy.deepcopy(GOOD)
    first = saved(draft)
    del first["marks"]["held_out-01"]
    assert merge(draft, CLAUSES, first)[2] == ["held_out-01"]
    assert merge(draft, CLAUSES, saved(draft))[2] == []
    assert merge(draft, CLAUSES, saved(draft, fact="wrong"))[2] == ["fact-01"]


def test_changing_the_question_or_its_rule_undoes_the_check():
    draft = copy.deepcopy(GOOD)
    merge(draft, CLAUSES, saved(draft))
    assert why_not_lock(draft, CLAUSES, HELD, counts=COUNTS) == []
    rules = copy.deepcopy(CLAUSES)
    rules["s:2.A"]["text"] += " Not on Sundays."
    assert why_not_lock(draft, rules, HELD, counts=COUNTS) == ["not checked by the owner: ['held_out-01']"]
    draft[0]["answers"] = ["Six hours."]
    assert why_not_lock(draft, CLAUSES, HELD, counts=COUNTS) == ["not checked by the owner: ['fact-01']"]


def test_an_answer_only_the_judge_checked_counts_until_it_changes_or_the_owner_is_asked():
    draft = copy.deepcopy(GOOD)
    judged = {"owner_checks": ["fact-01"], "passed": {q["id"]: mark_of(q, CLAUSES) for q in draft}}
    left = "not checked by the owner: ['fact-01']"
    assert why_not_lock(draft, CLAUSES, HELD, judged, counts=COUNTS) == [left]
    page = build(draft, CLAUSES, judged)
    assert "reading day" in page and "camel" not in page
    draft[2]["answers"] = ["Camels are not mentioned."]
    assert why_not_lock(draft, CLAUSES, HELD, judged, counts=COUNTS) == [
        "not checked by the owner: ['fact-01', 'not_covered-01']"]


def test_marks_that_do_not_fit_are_refused():
    draft = copy.deepcopy(GOOD)
    old = saved(draft)
    draft[0]["answers"] = ["Six hours."]
    with pytest.raises(ValueError, match="have changed"):
        merge(draft, CLAUSES, old)
    with pytest.raises(ValueError, match="do not exist"):
        merge(draft, CLAUSES, {"stamp": stamp(draft), "marks": {"gone-01": {"result": "right"}}})


def run(monkeypatch, *args):
    monkeypatch.setattr("sys.argv", ["lock_questions.py", *map(str, args)])
    try:
        lock_questions.main()
    except SystemExit as e:
        return str(e.code)


def test_whole_run_from_saved_marks_to_a_locked_test(tmp_path, monkeypatch):
    lock, path = tmp_path / "test_lock.json", tmp_path / "test_questions.jsonl"
    path.write_text("".join(json.dumps(q) + "\n" for q in GOOD), encoding="utf-8")
    (tmp_path / "held_out.txt").write_text("s 2\\..*\n", encoding="utf-8")
    marks = tmp_path / "from_browser.json"
    marks.write_text(json.dumps(saved(GOOD)), encoding="utf-8")
    monkeypatch.setattr(lock_questions, "PRIVATE", tmp_path)
    monkeypatch.setattr(lock_questions, "ROOT", tmp_path)
    monkeypatch.setattr(lock_questions, "read_judged", lambda: NOBODY)
    monkeypatch.setattr(lock_questions, "LOCK", lock)
    monkeypatch.setattr(lock_questions, "checksums", lambda folder=tmp_path: checksums(folder))
    monkeypatch.setattr(lock_questions, "verify", lambda: verify(lock, tmp_path))
    monkeypatch.setattr(lock_questions, "load", lambda: (
        [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()], CLAUSES, HELD))
    monkeypatch.setattr(lock_questions, "problems", lambda *a: problems(*a, COUNTS))

    assert "Not locked" in run(monkeypatch, "--lock") and not lock.exists()
    with pytest.raises(ValueError, match="not locked"):
        verify(lock, tmp_path)
    assert run(monkeypatch, marks) is None
    assert "Locked 3 questions" in run(monkeypatch, "--lock")
    verify(lock, tmp_path)
    public = lock.read_text(encoding="utf-8")
    assert "camel" not in public and "reading day" not in public
    assert "already locked" in run(monkeypatch, marks)
    path.write_text(path.read_text(encoding="utf-8").replace("6 hours", "7 hours"), encoding="utf-8")
    with pytest.raises(ValueError, match="has changed"):
        verify(lock, tmp_path)
