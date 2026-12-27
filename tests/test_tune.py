"""Cutting the rules into parts for training the search, on invented rules."""
from tune_search import alike, cut, groups, wrong_but_near


def rule(i, text):
    return {"id": i, "text": text}


RULES = [rule("a", "boats sail north every windy morning"), rule("b", "boats sail south every windy morning"), rule("c", "bells ring loudly"),
         rule("d", "umbrellas hang beside doors"), rule("e", "lamps glow green"), rule("f", "ropes need tar")]


def test_near_copies_and_rules_needed_together_stay_in_one_part():
    assert [set(p) for p in alike(RULES)] == [{"a", "b"}]
    asked = [{"clauses": ["b"]}, {"clauses": ["c", "d"]}, {"clauses": ["e"]}, {"clauses": ["f"]}]
    part = cut(RULES, asked, parts=3)
    assert set(part) == set("abcdef") and part["a"] == part["b"] and part["c"] == part["d"]
    assert set(part.values()) == {0, 1, 2}


def test_links_are_followed():
    assert sorted(map(sorted, groups("abcd", [("a", "b"), ("b", "c")]))) == [["a", "b", "c"], ["d"]]


def test_wrong_examples_are_never_right_copies_or_kept_out_rules():
    assert wrong_but_near(list("abcdef"), ["a"], {"a": {"b"}}, lambda i: i == "c", n=2) == ["d", "e"]
