"""New examples and spoiled copies made out of old ones, on invented rules."""
import random

import pytest

from spoil_sums import spoil
from sum_examples import example_faults
from sums import SUM, settle, work_out
from vary_sums import DUE, Skip, Swap, enough, facts, free_numbers, in_order, pick, turned, vary, without_a_sum

RULE = "A boat may stay for 5 weeks. A captain needs at least 9 years at sea. Two thirds of the crew must agree."
STAY = {"kind": "situation", "staff_group": "all", "clauses": ["b:1"], "questions": ["I came on 7 May. Can I stay until 1 June?"],
        "answers": ["A boat may stay for 5 weeks. Five weeks from 7 May is {7 May + 5 weeks = 11 June}, and 1 June is {1 June vs 11 June = earlier than} that, so yes, 1 June is in time."]}
CREW = {**STAY, "questions": ["Our crew has 30 members and 18 said yes. Is that enough?"],
        "answers": ["Two thirds of 30 is {2/3 of 30 = 20}, and there were only 18, which is {18 vs 20 = less than} 20. So no."]}
CAPTAIN = {**STAY, "questions": ["I have only 4 years at sea. Can I be captain?"], "answers": ["You need at least 9 years, so you are {9 years - 4 years = 5 years} short. So no."]}


@pytest.mark.parametrize("record", [STAY, CREW, CAPTAIN])
@pytest.mark.parametrize("turn", [True, False])
def test_the_sums_are_done_again_and_the_verdict_fits_them(record, turn):
    for seed in range(30):
        new = vary(record, RULE, random.Random(seed), turn)
        q, a = new["questions"][0], new["answers"][0]
        shown, _ = settle(a, f"{q} {RULE}")
        assert q != record["questions"][0] and example_faults([new], {"b:1": {"text": RULE, "section": "1"}}, {"b:1"}, set()) == []
        said = shown.rstrip(".").split("so ")[-1] if " vs " in a else shown
        yes = "earlier than" in a or "more than" in a
        assert ("yes" in said.lower()) == yes == ((record is STAY) != turn)


def test_what_followed_the_old_yes_goes_and_only_goes():
    assert turned("It is {5 vs 4 = more than} 4, so yes, 5 is fine. Ask first.") == "It is {5 vs 4 = more than} 4, so no."
    assert turned("It is more than {5 - 1 = 4}, which is {4 vs 5 = less than} 5, so yes.") == "It is {5 - 1 = 4}, which is {4 vs 5 = less than} 5, so no."
    assert enough(CAPTAIN["answers"][0], "", 11, RULE) == "You need at least 9 years, and 11 is {11 vs 9 years = more than} that. So yes, as far as the years go."
    assert "only" not in vary(CAPTAIN, RULE, random.Random(1), True)["questions"][0] and "only" not in vary(CREW, RULE, random.Random(1), True)["answers"][0]


def test_a_number_that_could_be_the_rules_or_is_not_used_stops_it():
    for question, answer in (("I have 5 boats and 30 men.", "{30 - 5 = 25}"), ("I came on 7 May 2026 with 30 men.", "{30 - 6 = 24}"), ("We have 8 men and 8 boats.", "{8 x 2 = 16}"), ("Who agrees?", "{2 + 4 = 6}")):
        with pytest.raises(Skip):
            free_numbers(question, answer, RULE)
    assert free_numbers("He has a 2:1 degree, scale 08, a two-year pass and 30 men.", "{30 - 6 = 24}, {2 + 1 = 3}, {8 - 2 = 6}", "") == [("number", 30)]


def test_parts_stay_smaller_than_the_whole_and_dates_in_order():
    for seed in range(60):
        whole, part = (int(w) for w in vary(CREW, RULE, random.Random(seed), True)["questions"][0].split() if w.isdigit())
        assert part < whole
    assert in_order(("5", "May", ""), ("1", "June", "")) and not in_order(("21", "June", ""), ("19", "June", "")) and in_order(("", "May", "2025"), ("", "April", "2026"))


def test_numbers_keep_the_way_they_were_written():
    swap = Swap()
    swap.put(("number", 4), 7)
    swap.put(("number", 1), 3)
    swap.put(("money", 5000), 65000)
    swap.date(("9", "May", "1978"), ("3", "July", "1980"))
    assert swap.text("Four men, 4 men, 1 year, N5,000, 4%, 4/5, 9 May, 9 May 1978, 9 May 1999, 1978") == "Seven men, 7 men, 3 years, N65,000, 4%, 4/5, 3 July, 3 July 1980, 3 July 1999, 1980"


def test_a_question_without_a_sum_gets_the_facts_of_one_with():
    assert facts("I came on 7 May. Can I stay until 1 June?") == "I came on 7 May." and facts("Can I stay until 1 June?") == "" and facts("I like boats. May I stay?") == ""
    other = lambda q, a="The harbour master.": {"kind": "fact", "staff_group": "all", "clauses": ["b:1"], "questions": [q], "answers": [a]}
    made = without_a_sum([STAY], [other("who lets a boat in?"), other("When must I go?"), other("May I stay 3 weeks?"), other("Who am I? A guest?"), other("Who pays?", "Which boat do you mean?")], random.Random(1))
    assert [(r["sort"], r["questions"], r["answers"]) for r in made] == [("none", ["I came on 7 May. Who lets a boat in?"], ["The harbour master."])]
    assert DUE.search("How much will I pay?") and not DUE.search("How much notice is needed, and for how many years?")


def test_throwing_one_out_does_not_change_the_others():
    rows = [{"clauses": [f"b:{n}"], "questions": [f"q{n}"], "of": [f"o{n}"]} for n in range(40)]
    first = pick(rows, 10, random.Random(3))
    again = pick(rows, 10, random.Random(3), out_of={first[4]["questions"][0]})
    assert again[:9] == first[:4] + first[5:] and len(again) == 10


def test_spoiled_copies_are_wrong_though_every_sum_in_them_is_right():
    none = {"sort": "none", **STAY, "questions": ["I came on 7 May. How long is a pass good?"], "answers": ["It is good for 8 days."]}
    answers = {"b:1": ["It is good for 8 days.", "Ask the harbour master."]}
    for seed in range(20):
        rows = spoil([STAY, CREW, CAPTAIN, none], lambda r: RULE, answers, {"limit": 1, "misread": 0, "source": 1, "verdict": 1, "other": 1}, random.Random(seed))
        assert len({r["of"] for r in rows}) == len(rows) and {"source", "verdict", "other"} <= {r["what"] for r in rows}
        for r in rows:
            a = r["example"]["answers"][0]
            assert all(work_out(m[1]) == m[2].strip() for m in SUM.finditer(a))
            assert a not in (STAY["answers"][0], CREW["answers"][0], CAPTAIN["answers"][0], none["answers"][0])


def test_faults_of_the_training_examples_are_found():
    clauses = {"b:1": {"text": RULE, "section": "1"}}
    faults = lambda *rows, shut=(): [w.split(":")[0] for _, w in example_faults(list(rows), clauses, {"b:1"}, set(shut))]
    assert faults(STAY, CREW, CAPTAIN) == []
    assert faults(STAY, STAY) == ["the same question twice"] and faults(STAY, shut=["b:1"]) == ["rule not for this set"]
    assert faults({**STAY, "sort": "none"}) == ["sort and sums do not agree"] and faults({**STAY, "answers": ["{7 May + 7 weeks = 25 June}."]}) == ["sum refused"]
