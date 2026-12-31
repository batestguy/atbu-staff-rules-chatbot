"""Reader's sets for stage 9, on invented rules."""
import random
from collections import Counter

import pytest

from manager import Trouble
from reader_sets import FEWEST, MOST, answered, ask_judge, build, declined, for_practice, read_verdict, sift, stamp

CLAUSES = {f"{b}:{n}": {"id": f"{b}:{n}", "doc_id": f"cos-{g}-2017", "staff_group": g, "section": str(n), "page_start": 1, "kind": "clause", "lead_in": "", "text": f"Boat {n} is {n} feet long."}
           for b, g in (("s", "senior"), ("j", "junior")) for n in range(60)}
PAIRS = [(f"s:{n}", f"j:{n}") for n in range(60)]
CLOSE = {i: {("j" if i[0] == "s" else "s") + i[1:]} for i in CLAUSES}
IDS = list(CLAUSES)
no = lambda i: False


def record(n, kind="fact", q="How long is the boat?", **kw):
    return {"kind": kind, "staff_group": "senior", "clauses": [f"s:{n}"], "questions": [q], "answers": [f"{n} feet."], **kw}


def shown(r, found=IDS, never=no, seed=1):
    return answered(r, found, CLAUSES, CLOSE, never, random.Random(seed))[0]


def test_the_needed_rule_is_always_there_even_if_the_search_missed_it():
    for seed in range(20):
        got = shown(record(50), IDS[:20], seed=seed)
        assert "s:50" in got and FEWEST <= len(got) <= MOST and len(set(got)) == len(got)


def test_the_twin_is_left_out_only_when_the_question_does_not_say_which_staff():
    found = ["j:5", "s:5", *IDS[20:40]]
    assert all("j:5" not in shown(record(5), found, seed=s) for s in range(20))
    assert any("j:5" in shown(record(5, q="I am senior staff. How long is it?"), found, seed=s) for s in range(20))
    clarify = record(5, "clarify", questions=["How long is it?", "Senior"], answers=["Senior or junior?", "5 feet."])
    assert all({"s:5", "j:5"} <= set(shown(clarify, IDS[20:40], seed=s)) for s in range(20))


def test_a_decline_shows_neither_the_rule_nor_its_twin():
    for seed in range(20):
        got, asked, said = declined(record(3), ["s:3", "j:3", *IDS[10:30]], CLOSE, no, random.Random(seed))
        assert not {"s:3", "j:3"} & set(got) and len(asked) == len(said) == 1 and "Source" not in said[0]


def test_the_sets():
    records = [record(n % 60, q=f"Senior staff question {n}?") for n in range(240)]
    nothing = [{"kind": "not_covered", "staff_group": "both", "clauses": [], "questions": [f"Is there a pool {n}?"], "answers": ["No rule says. Ask the harbour."]} for n in range(12)]
    never = lambda i: i in ("s:7", "j:7")
    sets = build(records, nothing, [IDS] * 240, [IDS] * 12, CLAUSES, PAIRS, never, size=40)
    rows = sets["train"] + sets["practice"]
    assert not any("s:7" in r["rules"] or "j:7" in r["rules"] or "s:7" in r["needed"] for r in rows)
    needed = {k: {i for r in v for i in r["needed"]} for k, v in sets.items()}
    assert needed["practice"] and not needed["train"] & needed["practice"]
    for some in sets.values():
        assert 0.2 < sum(r["kind"] == "declined" for r in some) / len(some) < 0.3
        assert all(set(r["needed"]) <= set(r["rules"]) for r in some)
    count = lambda k: Counter(len(r["rules"]) for r in rows if (r["kind"] == "declined") == k)
    assert set(count(True)) == set(count(False)) == set(range(FEWEST, MOST + 1))
    assert "No rule says." in [r["answers"][0] for r in rows]
    assert sets == build(records, nothing, [IDS] * 240, [IDS] * 12, CLAUSES, PAIRS, never, size=40)


def test_large_families_stay_in_training():
    records = [record(1)] * 30 + [record(n) for n in range(2, 12)]
    assert for_practice(records, PAIRS, random.Random(1), size=5).isdisjoint(range(30))


ROW = {"kind": "declined", "questions": ["How long is boat 9?"], "rules": ["s:1", "s:2", "s:3"], "needed": [], "answers": ["Not there."]}


def test_only_declines_judged_unanswerable_stay():
    rows = [{**ROW, "rules": [f"s:{n}"]} for n in range(4)] + [{**ROW, "kind": "fact"}]
    judged = {stamp(r, CLAUSES): {"answer": a} for r, a in zip(rows, ("full", "part", "none"))}
    kept, count = sift(rows, CLAUSES, judged)
    assert kept == rows[2:] and count == {"full": 1, "part": 1, "none": 1, "not judged": 1}


def test_a_verdict_holds_only_for_what_was_read():
    assert len({stamp(r, CLAUSES) for r in (ROW, {**ROW, "rules": ROW["rules"][::-1]}, {**ROW, "questions": ["How wide?"]})}) == 3


def test_the_judge_is_asked_again_after_a_bad_reply_but_not_after_a_refusal():
    reply = lambda text: {"choices": [{"message": {"content": text}}], "model": "m", "usage": {}}
    replies = [reply("no json"), Trouble("too slow"), reply('{"answer": "maybe"}'), reply('{"answer": "part", "rules": [1]}')]

    def send(body, seconds):
        got = replies.pop(0)
        if isinstance(got, Trouble):
            raise got
        return got
    assert ask_judge(ROW, CLAUSES, send, wait=lambda s: None)["answer"] == "part" and not replies
    replies = [Trouble("refused: 402")]
    with pytest.raises(SystemExit):
        ask_judge(ROW, CLAUSES, send, wait=lambda s: None)
    assert read_verdict(None) is None and read_verdict("[]") is None
