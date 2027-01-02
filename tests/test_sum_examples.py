"""The questions and sheets for sums done by code, on invented rules."""
from judge_training import sheets
from sum_examples import deal, draw, sum_faults
from test_training import GOOD, RULES


def test_whole_families_are_set_aside():
    rules, pairs = {f"r:{n}" for n in range(20)}, [("r:1", "r:2"), ("r:2", "r:3")]
    for seed in range(20):
        mine = set(draw(rules, pairs, seed, 6))
        assert len(mine & {"r:1", "r:2", "r:3"}) in (0, 3) and draw(rules, pairs, seed, 6) == sorted(mine)


def test_sums_that_cannot_be_done_or_are_not_in_the_answer_are_found():
    clauses = {"b:1": {"lead_in": "", "text": "A boat may stay for four weeks."}}
    good = {"sort": "sum", "clauses": ["b:1"], "questions": ["I came on 5 May. May I stay until 10 June?"], "answers": ["Four weeks from 5 May is 2 June, so no."], "sums": ["5 May + 4 weeks", "10 June vs 2 June"]}
    assert sum_faults(good, clauses) == []
    for bad in ({"sums": ["5 May + 3 weeks"]}, {"sums": ["5 May for 4 weeks"]}, {"sums": []}, {"sort": "none"}):
        assert len(sum_faults({**good, **bad}, clauses)) == 1


def test_a_spoiled_copy_is_on_the_other_sheet():
    made = lambda n: {**GOOD, "questions": [f"May I read book {n}?"]}
    planted = [{"of": f"May I read book {n}?", "what": "slip", "example": made(n)} for n in range(10)]
    out = sheets(*deal([made(n) for n in range(10)], planted, [made(n) for n in range(90, 96)], "12"), {i: {"section_title": "", **c} for i, c in RULES.items()})
    for _, key in out.values():
        real, spoiled = {k["question"] for k in key.values() if "question" in k}, {k["of"] for k in key.values() if "of" in k}
        assert len(spoiled) == 5 and len(real) == 8 and not real & spoiled


def test_a_sentence_is_added_only_to_the_answer_it_was_written_for():
    import pytest
    from sum_examples import mend
    rows = [{"questions": ["May I keep a boat?"], "answers": ["Yes, for {2 + 2 = 4} weeks."]}, {"questions": ["And a kite?"], "answers": ["No."]}]
    new = {"May I keep a boat?": {"was": "Yes, for {2 + 2 = 4} weeks.", "add": "Ask the Harbour Officer."}}
    assert [r["answers"] for r in mend(rows, new)] == [["Yes, for {2 + 2 = 4} weeks. Ask the Harbour Officer."], ["No."]] and rows[0]["answers"] == ["Yes, for {2 + 2 = 4} weeks."]
    with pytest.raises(ValueError):
        mend([{**rows[0], "answers": ["Yes."]}], new)


def test_a_mended_answer_counts_only_once_it_is_passed_in_its_new_words(tmp_path, monkeypatch):
    import json
    import sum_examples as s
    (tmp_path / "judge").mkdir()
    put = lambda name, what: (tmp_path / name).write_text(json.dumps(what), encoding="utf-8")
    for f in s.EXAMPLES:
        (tmp_path / f"{f}.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "marked.jsonl").write_text(json.dumps({"questions": ["A?"], "answers": ["Yes."]}) + "\n", encoding="utf-8")
    put("judge/examples_report.json", {"rejected": {}})
    monkeypatch.setattr(s, "FOLDER", tmp_path)
    assert len(s.passed()) == 1
    put("mended.json", {"A?": {"was": "Yes.", "add": "But ask."}})
    assert s.passed() == []
    put("judge/mended_report.json", {"passed": {"A?": ["Yes. But do not."]}})
    assert s.passed() == []
    put("judge/mended_report.json", {"passed": {"A?": ["Yes. But ask."]}})
    assert [r["answers"] for _, r in s.passed()] == [["Yes. But ask."]]


def test_the_sheet_for_mended_answers_hides_them_among_others():
    from sum_examples import among_passed
    row = lambda q, rule: {"questions": [q], "answers": ["x"], "clauses": [rule]}
    others = [row(f"q{n}", f"r{n}") for n in range(60)]
    planted = [{"of": f"q{n}", "what": "limit", "example": row(f"q{n}", f"r{n}")} for n in range(30)]
    some, spoiled = among_passed([row("mine", "r0")], planted, others)
    asked = [r["questions"][0] for r in some] + [p["of"] for p in spoiled]
    assert len(some) == 21 and len(spoiled) == 20 and len(set(asked)) == 41 and "q0" not in asked
