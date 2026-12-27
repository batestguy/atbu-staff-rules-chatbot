"""The AI judges' sheets for the second test, on invented rules (not from ATBU or any real university)."""
import copy
import json

import pytest

import judge_questions
from judge_questions import good_judge, passed_by_both, record, score, sheets, unfair
from question_page import mark_of

CLAUSES = {f"policy-ai:{n}": {"id": f"policy-ai:{n}", "doc_id": "policy-ai", "section": str(n), "section_title": "Boats", "page_start": n, "lead_in": "",
                              "text": f"A ferry of class {n} carries {n * 10} goats."} for n in range(1, 61)}
QUESTIONS = [{"id": f"fact-{n:02}", "type": "fact", "questions": [f"How many goats go on ferry {n}?"], "answers": [f"{n * 10} goats."],
              "key_facts": [str(n * 10)], "clauses": [f"policy-ai:{n}"], "worked_out": [], "checked_by_owner": False} for n in range(1, 61)]
PLANTED = [{"of": q["id"], "judge": "ab"[n % 2], "what": "number", "question": {**q, "answers": ["7 goats."]}} for n, q in enumerate(QUESTIONS[:40])]


def test_a_required_fact_must_be_in_the_answer_as_whole_words():
    q = {**QUESTIONS[0], "answers": ["You know the ten goats."]}
    assert unfair([{**q, "key_facts": ["10|Ten", "goats"]}]) == []
    assert unfair([{**q, "answers": ["The ferry\u2019s part\u2013time crew, 2026-2027."], "key_facts": ["ferry's part-time", "2026 2027"]}]) == []
    assert unfair([{**q, "key_facts": ["ten", "no|goat"]}]) == ["fact-01: its own answer does not say required fact 2"]


def says(key, planted="wrong", **others):
    return {n: {"verdict": planted if "planted" in k else others.get(k["id"].replace("-", "_"), "right"), "why": "because"} for n, k in key.items()}


def test_every_question_is_judged_once_and_never_beside_its_spoiled_copy():
    for judge in "ab":
        made = sheets(QUESTIONS, PLANTED, CLAUSES, set(), judge, 1)
        assert sorted(k["id"] for _, key in made for k in key.values() if "id" in k) == [q["id"] for q in QUESTIONS]
        assert [sum("planted" in k for k in key.values()) for _, key in made] == [10, 10]
        for text, key in made:
            assert not {k.get("id") for k in key.values()} & {k.get("of") for k in key.values()} - {None}
            assert text.count("ITEM ") == len(key) == 40 and "fact-" not in text and "planted" not in text


def test_a_short_round_shows_what_is_left_among_passed_ones():
    passed = {q["id"] for q in QUESTIONS[3:]}
    (text, key), = sheets(QUESTIONS, PLANTED, CLAUSES, passed, "a", 2)
    real = {k["id"] for k in key.values() if "id" in k}
    assert {"fact-01", "fact-02", "fact-03"} <= real and len(real) == 28
    spoiled = {k["of"] for k in key.values() if "of" in k}
    assert len(spoiled) == 20 and spoiled <= passed and not spoiled & real


def test_a_judge_who_misses_too_many_is_not_counted():
    keys = [key for _, key in sheets(QUESTIONS, PLANTED, CLAUSES, set(), "a", 1)]
    caught, planted, right, wrong = score(keys, [says(k, fact_05="wrong") for k in keys])
    assert good_judge(caught, planted) and len(right) == 59 and wrong == {"fact-05": "because"}
    caught, planted, _, _ = score(keys, [says(keys[0]), says(keys[1], planted="right")])
    assert not good_judge(caught, planted)
    assert not good_judge([1] * 5, [1] * 5)
    with pytest.raises(ValueError, match="needs one verdict"):
        score(keys, [says(keys[0]), {}])


def test_both_judges_must_pass_the_present_wording():
    marks = {q["id"]: mark_of(q, CLAUSES) for q in QUESTIONS}
    judged = record(record({"rounds": []}, "a", marks, {}), "b", marks, {})
    assert len(passed_by_both(QUESTIONS, CLAUSES, judged)) == 60
    changed = copy.deepcopy(QUESTIONS)
    changed[0]["answers"] = ["Ten goats."]
    assert "fact-01" not in passed_by_both(changed, CLAUSES, judged)
    assert "fact-02" not in passed_by_both(QUESTIONS, CLAUSES, record(judged, "b", {}, {"fact-02": "no"}))


def test_the_second_test_has_its_own_lock_and_folder():
    import lock_questions
    assert judge_questions.LOCK != lock_questions.LOCK and judge_questions.FOLDER != lock_questions.PRIVATE
    assert sum(judge_questions.COUNTS.values()) == 100


def test_whole_run_to_a_locked_test_that_notices_a_changed_rule(tmp_path, monkeypatch):
    folder, rules = tmp_path / "second", copy.deepcopy(CLAUSES)
    folder.mkdir()
    (tmp_path / "eval").mkdir()
    (tmp_path / ".tmp").mkdir()
    (folder / "test_questions.jsonl").write_text("".join(json.dumps(q) + "\n" for q in QUESTIONS), encoding="utf-8")
    (folder / "planted.jsonl").write_text("".join(json.dumps(p) + "\n" for p in PLANTED), encoding="utf-8")
    (folder / "held_out.txt").write_text("", encoding="utf-8")
    for name, value in {"ROOT": tmp_path, "FOLDER": folder, "LOCK": tmp_path / "eval" / "lock.json", "load": lambda _: (QUESTIONS, rules, None),
                        "problems": lambda *_: []}.items():
        monkeypatch.setattr(judge_questions, name, value)

    def run(*args):
        monkeypatch.setattr("sys.argv", ["judge_questions.py", *args])
        try:
            judge_questions.main()
        except SystemExit as e:
            return str(e.code)

    assert "60 questions have not been passed" in run("--lock")
    assert run("--make", "1") is None
    for at in (tmp_path / ".tmp").glob("judge_key_r1_*.json"):
        key = json.loads(at.read_text(encoding="utf-8"))
        (folder / "judge" / f"{at.stem.replace('judge_key_', '')}_answers.json").write_text(json.dumps(says(key)), encoding="utf-8")
    assert "judged already" in run("--make", "1")
    assert run("--mark", "1") is None
    assert "judged already" in run("--mark", "1")
    assert "Locked 60 questions" in run("--lock")
    assert "goats" not in judge_questions.LOCK.read_text(encoding="utf-8")
    judge_questions.verify_second()
    assert "already locked" in run("--mark", "2")
    rules["policy-ai:7"]["text"] += " Not on Sundays."
    with pytest.raises(ValueError, match="has changed"):
        judge_questions.verify_second()
