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
