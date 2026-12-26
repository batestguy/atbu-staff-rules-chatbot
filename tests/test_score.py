from score_practice import kind, numbers, score, split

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
