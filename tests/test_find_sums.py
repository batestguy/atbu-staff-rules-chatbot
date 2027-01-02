"""Finding the sum behind a stated result, and marking comparisons, on invented rules."""
import pytest

from find_sums import compare, find, verdict_last
from mark_sums import mark, whole
from sums import settle

RULES = "A diver needs 6 years at sea. A boat may stay for 4 weeks. Half of the fee is paid. Rest is three days per month. A cook serves five years, and may stay for five more. At least 2/3 of the crew must agree. No one pays over N800."


@pytest.mark.parametrize("question, answer, sum_", [
    ("I have 4 years.", "You need 6 years, so you are 2 years short.", "{6 years - 4 years = 2 years}"),
    ("I came on 5 May.", "2 June, as a boat may stay for 4 weeks.", "{5 May + 4 weeks = 2 June}"),
    ("My fee is N5,000.", "N2,500, because you pay half.", "{1/2 of N5,000 = N2,500}"),
    ("I worked 5 months.", "15 days, at three days per month.", "{3 days x 5 = 15 days}"),
    ("We are 31.", "At least 2/3 must agree, so that is 21.", "{at least 2/3 of 31 = 21}"),
    ("I joined on 1 May 2026.", "Five years, and five more, so ten years.", "{5 years + 5 years = 10 years}"),
    ("There were 20 trips and I missed 3.", "You made 17.", "{20 - 3 = 17}"),
])
def test_the_sum_behind_a_result_is_found_and_the_words_stay(question, answer, sum_):
    marked, missing = find(answer, question, RULES)
    assert sum_ in marked and not missing
    assert mark(answer, RULES, question)[1] == ""


def test_an_earlier_result_comes_first():
    marked, _ = find("75% of 28 is {75% of 28 = 21}, so with 20 you are one short.", "There were 28 trips and I made 20.", "You need 75%.")
    assert marked.endswith("you are {21 - 20 = 1} short.")


def test_nothing_is_marked_where_no_sum_or_more_than_one_gives_it():
    assert find("You get 13.", "I have 4.", RULES) == ("You get 13.", ["13: no sum gives it"])
    marked, missing = find("With 9 and 2, or 10 and 3, it is 7.", "I have 9, 2, 10 and 3.", RULES)
    assert "{" not in marked and " or " in missing[0]
    # a number of a rule that neither the question nor the answer names is not used: 6 - 4 would give 2
    assert "{" not in find("That makes 2.", "I have 4.", "Six boats.")[0]


def test_years_between_two_years_are_not_taken_from_other_numbers():
    marked, missing = find("The limit is five years and yours ended only 3 years ago.", "It was for 2 years, until 2023, and it is 2026.", "Five years.")
    assert "5 years - 2 years" not in marked


@pytest.mark.parametrize("answer, question, comparison", [
    ("Four weeks from 5 May is {5 May + 4 weeks = 2 June}, so yes, 1 June is in time.", "From 5 May to 1 June?", ", and 1 June is {1 June vs 2 June = earlier than} that, so yes, it is in time."),
    ("Four weeks from 5 May is {5 May + 4 weeks = 2 June}, so no, not then.", "From 5 May to 9 June?", ", and 9 June is {9 June vs 2 June = later than} that, so no, not then."),
    ("You need 6 years. From 2010 to 2018 is {2018 - 2010 = 8} years, so yes.", "From 2010 to 2018?", " years, which is {8 vs 6 = more than} 6 years, so yes."),
    ("Half of 24 is {1/2 of 24 = 12}, and 13 is more, so yes.", "I have 24 and lost 13.", ", and 13 is {13 vs 12 = more than} that, so yes."),
    ("Three months from 1 October is {1 October + 3 months = 1 January}, so yes, 20 December is in time.", "3 months from 1 October, 20 December?", "{20 December vs 1 October + 3 months = earlier than}"),
])
def test_a_comparison_is_marked_before_the_yes_or_no(answer, question, comparison):
    new = compare(answer, question, RULES)
    assert comparison in new
    settle(new, f"{question} {RULES} 50%")


def test_what_is_left_of_a_limit_is_not_held_against_it():
    text = "You may use 6 days. 9 minus 6 is {9 - 6 = 3}, so no, not all."
    assert compare(text, "I need 9 days.", "You may use 6 days.") == text
    assert compare("It is {5 May + 4 weeks = 2 June}.", "On 5 May.", RULES) == "It is {5 May + 4 weeks = 2 June}."


def test_yes_or_no_goes_behind_the_sum():
    assert verdict_last("No. You are {6 years - 4 years = 2 years} short.") == "You are {6 years - 4 years = 2 years} short. So no."
    assert verdict_last("No. You may not.") == "No. You may not."
    assert verdict_last("No, unless you are {6 - 4 = 2} short.").startswith("No, unless")


def test_a_whole_example_keeps_the_old_answer_and_says_if_the_words_changed():
    clauses = {"x": {"text": RULES}}
    new, why = whole({"questions": ["I have 4 years. May I dive?"], "answers": ["No. You need 6 years, so you are 2 years short."], "clauses": ["x"]}, clauses, last=True)
    assert why == "" and new["changed"] and new["was"] == ["No. You need 6 years, so you are 2 years short."]
    assert new["answers"] == ["You need 6 years, so you are {6 years - 4 years = 2 years} short. So no."]
    assert whole({"questions": ["Hello?"], "answers": ["Hello."], "clauses": ["x"]}, clauses)[1] == "no sum recognised"
