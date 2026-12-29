"""Cutting the rules into parts for training the search, on invented rules."""
from tune_search import MERGES, choose, cut, groups, relatives, wrong_but_near


def rule(i, text):
    return {"id": i, "text": text}


RULES = [rule("a", "boats sail north every windy morning"), rule("b", "boats sail south every windy morning"), rule("c", "bells ring loudly"),
         rule("d", "umbrellas hang beside doors"), rule("e", "lamps glow green"), rule("f", "ropes need tar")]


def test_near_copies_and_rules_needed_together_stay_in_one_part():
    assert [set(p) for p in relatives(RULES)] == [{"a", "b"}]
    asked = [{"clauses": ["b"]}, {"clauses": ["c", "d"]}, {"clauses": ["e"]}, {"clauses": ["f"]}]
    part = cut(RULES, asked, relatives(RULES), parts=3)
    assert set(part) == set("abcdef") and part["a"] == part["b"] and part["c"] == part["d"]
    assert set(part.values()) == {0, 1, 2}


def test_links_are_followed():
    assert sorted(map(sorted, groups("abcd", [("a", "b"), ("b", "c")]))) == [["a", "b", "c"], ["d"]]


def test_wrong_examples_are_never_right_copies_or_kept_out_rules():
    assert wrong_but_near(list("abcdef"), ["a"], {"a": {"b"}}, lambda i: i == "c", n=2) == ["d", "e"]


def test_a_long_run_of_the_same_words_or_an_introduction_makes_close_relatives():
    same = "every keeper of the harbour lamp must light it before dusk and put it out after dawn"
    long = rule("a", same), rule("b", same + " unless fog lies on the water, when boats, bells, ropes, umbrellas, kites, tar, sails, masts, decks, oars, nets, hooks, anchors need watching")
    under = rule("c", "No crew member may do any of these on deck:"), {**rule("d", "fly kites"), "lead_in": "No crew member may do any of these on deck:"}
    assert [set(p) for p in relatives([*long, *under])] == [{"a", "b"}, {"c", "d"}]
    assert relatives([rule("a", "boats"), {**rule("b", "tar"), "lead_in": "all boats:"}]) == []      # one word in common is no introduction


def test_the_simplest_setting_within_a_point_of_the_best_is_chosen():
    shares = {(t, m): 0.80 for t in ("plain", "hard", "hard-long") for m in MERGES}
    assert choose(shares) == ("plain", "both")
    assert choose({**shares, ("hard-long", "meaning x3"): 0.90, ("hard", "meaning x2"): 0.892, ("hard", "both"): 0.889}) == ("hard", "meaning x2")
