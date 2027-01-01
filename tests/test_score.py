from score_practice import even_marks, kind, numbers, own_numbers, places, points_to, says_nothing_found, score, split

S = "\n\nSource: Senior staff rules, section 1.A, page 2."


def test_answers_are_sorted_by_what_they_do():
    assert kind("Six hours." + S) == "answered"
    assert kind("Are you senior or junior staff?") == "asked back"
    assert kind("The rules do not mention boats.") == "declined"
    assert split("Yes.\n\nSources: Senior staff rules, section 1.A, page 2; Junior staff rules, section 3, page 9.")[1] == {
        "Senior staff rules, section 1.A, page 2", "Junior staff rules, section 3, page 9"}


def test_numbers_match_in_words_or_figures_and_leave_out_the_source():
    assert numbers("Six (6) hours, or N1,500." + S) == {"6", "1500"}


def test_a_wrong_number_and_a_wrong_rule_are_counted():
    rows = [{"wanted": "Six hours." + S, "got": "6 hours." + S},
            {"wanted": "Six hours." + S, "got": "Seven hours.\n\nSource: Senior staff rules, section 9, page 2."},
            {"wanted": "The rules do not mention boats.", "got": "Yes, two boats." + S}]
    out = score(rows)
    assert out["should be answered"] == [2, 2] and out["should be declined"] == [0, 1]
    assert out["names the right rule"] == [1, 2] and out["has every number"] == [1, 2]
    assert out["has a number the right answer lacks"] == [1, 2]


def test_a_rule_is_found_in_free_text_only_when_its_number_is_whole():
    assert places("Yes.\n\nSources: Senior staff rules, section App. III.XIV #2, page 115; ATBU Act, section 3(1)(b), page 3.") == {"App. III.XIV #2", "3(1)(b)"}
    assert points_to("See **Section 4.2**.", "4.2") and points_to("under Rule 3 (1)(b), yes", "3(1)(b)")
    assert points_to("(Junior staff rules, section App. III.XVII, page 57)", "App. III.XVII") and points_to("section 27 (printed as 24)(1)", "27(1)")
    assert places("Yes.\n\nSource: ATBU Act, section 28 (printed as 25), school, page 17.") == {"28"}
    assert not any(points_to(t, "4.2") for t in ("Section 14.2", "Section 4.2.1", "Section 4.2(a)", "Section 5.4.2"))


def test_numbers_of_a_list_are_not_invented_numbers():
    rules = "RULES\n\n[Boat rules, section 7, page 9]\nA boat may stay 3 days.\n\nQUESTION: I came on 12 May."
    assert own_numbers("**1. Time:** 3 days from 12 May (section 7).\n2. Under Rule 2, leave.", rules) == set()
    assert own_numbers("You may stay 5 days.", rules) == {"5"}


def test_declines_are_seen_in_either_models_words():
    for t in ("The rules given here do not answer that question.", "**I cannot answer your question.** The text has nothing on boats.",
              "Based on the rules provided, there is **no specific limit**.", "The rules don't say whether boats are allowed."):
        assert says_nothing_found(t)
    assert not says_nothing_found("**No, you cannot keep a boat.** Rule 7 forbids it.")
    assert not says_nothing_found("The rules do not mention boats by name." + S)


def test_both_models_are_marked_alike():
    rows = [{"wanted": "Six hours." + S, "got": "Under Section 1.A it is 6 hours."}, {"wanted": "Six hours." + S, "got": "9 hours."},
            {"wanted": "The rules do not mention boats.", "got": "Yes, four boats."}]
    out = {k: sum(v.values()) for k, v in even_marks(rows, ["[Senior staff rules, section 1.A, page 2] six hours"] * 3).items()}
    assert out == {"points to the right rule": 1, "gives every number": 1, "has a number the rules lack": 2, "declines when it should": 0,
                   "declines when it should not": 0, "cut off before its end": 0}
