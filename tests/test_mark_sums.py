"""Putting the sums of judged answers between braces, on invented rules."""
import pytest

from mark_sums import braces, mark
from sums import settle

RULE = "A boat may stay for 4 weeks. Half of the fee, or 75% of it, is paid. A crew serves 2 years. A pass lasts 48 months. Rest is three days per month."


@pytest.mark.parametrize("question, answer, sum_", [
    ("I came on 5 May.", "Four weeks from 5 May is 2 June, so that is the last day.", "{5 May + 4 weeks = 2 June}"),
    ("I leave on 30 June.", "Four weeks before 30 June is 2 June.", "{30 June - 4 weeks = 2 June}"),
    ("I joined on 1 May 2026.", "Two years from 1 May 2026 end on 30 April 2028.", "{1 May 2026 for 2 years = 30 April 2028}"),
    ("I was away from 3 June to 9 June.", "From 3 June to 9 June is 7 days.", "{3 June to 9 June = 7 days}"),
    ("I was away from 3 to 9 June.", "3 to 9 June is 7 days.", "{3 June to 9 June = 7 days}"),
    ("The fee is N5,000.", "Half of N5,000 is N2,500.", "{1/2 of N5,000 = N2,500}"),
    ("There are 28 trips.", "75% of 28 is 21, so go.", "{75% of 28 = 21}"),
    ("I pay N500 and N700.", "You pay N500 + N700 = N1,200.", "{N500 + N700 = N1,200}"),
    ("I had 4 months.", "Four months at three days each is 12.", "{4 x 3 = 12}"),
    ("I began in 2010, it is 2026.", "From 2010 to 2026 is 16 years.", "{2026 - 2010 = 16}"),
])
def test_a_sum_is_marked_and_staff_read_the_same_words(question, answer, sum_):
    marked, why = mark(answer, f"{question} {RULE}")
    assert why == "" and sum_ in marked and settle(marked, f"{question} {RULE}")[0] == answer


def test_two_sums_where_the_second_rests_on_the_first():
    marked, why = mark("48 months is 4 years, so from May 2024 that is May 2028.", f"I got it in May 2024. {RULE}")
    assert why == "" and marked == "48 months is {48 months in years = 4 years}, so from May 2024 that is {May 2024 + 4 years = May 2028}."


def test_a_number_in_words_becomes_figures_and_a_plain_one_is_no_number():
    assert mark("48 months is four years, so ask this one.", RULE) == ("48 months is {48 months in years = 4 years}, so ask this one.", "")
    assert mark("Half of 28 is 14.", "There are 28. You need 50%.")[1] == ""
    assert mark("75% of 28 is 21, so you are one short.", f"28 trips. {RULE}")[1] == "not accounted for: 1 short, 1"
    assert mark("75% of 28 is 21, and 22 is more.", f"28 trips, 22 done. {RULE}")[1] == ""
    assert mark("75% of 28 is 21, so pay N500 a month more.", f"28 trips, N500 now. {RULE}")[1] == "not accounted for: n500 a month more"      # N500 is known, but not as a result
    assert mark("28 minus 21 is 7, so you need 7 more.", f"28 trips, 21 done. {RULE}")[1] == ""


def test_what_is_wrong_or_half_done_is_not_called_ready():
    assert braces("Four weeks from 5 May is 3 June.") == "Four weeks from 5 May is 3 June."                     # a wrong result is never marked
    assert mark("Stay as you are.", RULE)[1] == "no sum recognised"
    assert "refused" in mark("Five weeks from 5 May is 9 June.", f"I came on 5 May. {RULE}")[1]                  # five stands nowhere
    assert mark("75% of 28 is 21, so you are 9 short.", f"28 trips. {RULE}")[1] == "not accounted for: 9 short, 9"
    assert "3 july" in mark("Four weeks from 5 May is 2 June, or 3 July.", f"I came on 5 May. {RULE}")[1]
