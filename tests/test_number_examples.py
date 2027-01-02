from check_training import rare, runs
from number_examples import close_to, faults, free_rules, unseen_rules

RULE = {"kind": "clause", "off_page": False, "section": "1.A", "chapter": "1"}
CLAUSES = {f"s:{n}": {**RULE, "id": f"s:{n}"} for n in range(6)}


def test_rules_of_a_test_or_of_practice_and_their_relatives_are_shut():
    assert close_to({"s:0"}, [("s:1", "s:0"), ("s:2", "s:3")]) == {"s:0", "s:1"}
    free = free_rules({**CLAUSES, "s:6": {**RULE, "id": "s:6", "kind": "heading"}}, [("s:1", "s:0"), ("s:2", "s:3")], lambda i: i == "s:0", {"s:3"})
    assert free == {"s:4", "s:5"}


def test_the_test_questions_get_only_what_practice_kept_out_and_no_locked_rule():
    pairs = [("s:1", "s:0"), ("s:3", "s:2"), ("s:3", "s:1")]
    unseen = unseen_rules(CLAUSES, pairs, lambda i: i == "s:0", {"s:3", "s:1"})
    assert unseen == {"s:2", "s:3"}
    assert not unseen & free_rules(CLAUSES, pairs, lambda i: i == "s:0", {"s:3", "s:1"})


def test_a_shut_rule_an_unknown_sort_and_a_practice_question_are_found():
    asked = [(runs(q), rare(q)) for q in ["How many boats may a harbour master keep in winter?"]]
    good = {"sort": "sum", "clauses": ["s:4"], "questions": ["My boat came on 3 May. When must it leave?"]}
    assert faults([good], {"s:4"}, asked) == []
    bad = [{**good, "clauses": ["s:0"]}, {**good, "sort": "other"}, {**good, "questions": ["May a harbour master keep many boats in winter?"]}]
    assert [n for n, _ in faults(bad, {"s:4"}, asked)] == [1, 2, 3]
