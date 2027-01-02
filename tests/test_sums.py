"""The calculator for Reader's sums. Every rule here is invented."""
import random
from datetime import date, timedelta

import pytest

from steps import COMPARE, check, no_verdict
from sums import MONTHS, Unreadable, has_figure, numbers_in, plain, settle, unknown, work_out, worked_out, write_answer

RIGHT = {
    # a date plus or minus
    "5 May + 4 weeks": "2 June", "30 June - 4 weeks": "2 June", "3 March + 6 weeks": "14 April", "30 September - 10 weeks": "22 July", "30 September 2027 − 3 months": "30 June 2027",
    "20 November 2026 + 3 months": "20 February 2027", "31 January 2027 + 1 month": "28 February 2027", "31 January 2028 + 1 month": "29 February 2028", "29 February 2028 + 1 year": "28 February 2029",
    "31 August + 1 month": "30 September", "October 2025 + 12 months": "October 2026", "July 2026 + 30 months": "January 2029", "August + 9 months": "May",
    "1 August 2021 + 2 years + 2 years": "1 August 2025", "20 December + 21 days": "10 January",
    # the last day of a period
    "1 May 2026 for 2 years": "30 April 2028", "1 September for 16 weeks": "21 December", "1 March for 28 days": "28 March", "1 March 2024 for 1 year": "28 February 2025", "31 August 2026 for 6 months": "28 February 2027",
    "15 June for 1 day": "15 June", "1 May 2024 for 2 years + 2 years": "30 April 2028", "1 January 2025 for 5 years + 1 year": "31 December 2030",
    # how long
    "3 June to 30 June": "28 days", "14 September to 30 September": "17 days", "20 December to 5 January": "17 days", "30 June to 30 November in months": "5 months", "October 2022 to August 2025": "34 months",
    "June 1974 to January 2025 in years": "50 years", "3 May 1976 to 20 August 2025 in years": "49 years",
    "48 months in years": "4 years", "16 weeks in days": "112 days", "48 hours in days": "2 days", "1 week in days": "7 days", "24 hours in days": "1 day",
    # shares
    "75% of 28": "21", "1/3 of N240,000": "N80,000", "50% of N5,000,000": "N2,500,000", "2/3 of 50": "33.33", "at least 2/3 of 50": "34", "at least 2/3 of 18": "12", "at most 1/3 of 50": "16",
    "1/3 of N100,000": "N33,333.33", "2.5% of 400": "10", "majority of 40": "21", "majority of 25": "13", "majority of 1": "1",
    "smaller of 50 and 40": "40", "larger of 6 and 4": "6", "earlier of 1 February 2027 and 1 June 2027": "1 February 2027", "later of 1 February and 1 June": "1 June",
    # plain sums
    "N65,000 + N20,000": "N85,000", "1978 + 50": "2028", "21 - 8": "13", "21 days - 8 days": "13 days", "4 x 3": "12", "3 x 3 + 2 x 4": "17", "N45,000 / 3": "N15,000", "N6,000,000 ÷ 120": "N50,000", "20 - 3 x 4": "8",
    "5 x 3 days": "15 days", "7 / 2": "3.5", "N90,000 / N30,000": "3", "10 - 10": "0", "2 days - 1 day": "1 day",
    # more or less
    "19 vs 21": "less than", "85,000 vs 80,000": "more than", "12 vs 12": "equal to", "1.85 vs 2.00": "less than", "N65,000 + N20,000 vs 1/3 of N240,000": "more than", "28 days vs 21 days": "more than", "28 days vs 21": "more than",
    "20 October 2026 vs 31 December 2026 - 3 months": "later than", "20 October vs 31 December - 3 months": "later than", "1 June vs 10 March + 3 months": "earlier than", "20 December vs 1 October + 3 months": "earlier than",
    "1 October + 3 months vs 20 December": "later than", "5 January vs 1 October + 3 months": "later than", "10 April vs 31 March": "later than", "September 2025 vs October 2023 + 24 months": "earlier than", "2 June vs 5 May + 4 weeks": "the same as",
}
REFUSED = [
    "", "May I go", "5 May", "5 May + 4", "5 May + 4 moons", "31 June + 1 week", "29 February 2027 + 1 day", "5 May + 48 hours", "May 2026 + 3 weeks", "5 May + 1 week - 1 day", "5 May x 2",
    "20 February + 3 weeks", "31 December + 2 months", "1 February to 1 April", "29 February + 1 year",       # no year given, and a leap year would change it
    "30 June 2026 to 1 June 2026", "1 January 2026 to 31 December 2026 in months", "5 May 2026 to 6 June", "May 2026 to June 2026 in days", "50 months in years", "4 weeks in months",
    "1/0 of 5", "5 / 0", "5 - 8", "N5,000 + 3", "N5 x N5", "3 days + 2 weeks", "N5,000 vs 5,000", "5 May vs 3", "3 days vs 2 weeks", "20 December vs 1 January", "5 May vs May", "5 May 2026 vs 6 May", "1 vs 2 vs 3",
    "majority of N40", "majority of 4.5", "smaller of 5 May and 6 May", "1,00 + 5", "(3 + 4) x 2", "two + three", "5 May 2026 + 9999 years", "5+4", "__import__('os')", "2 ** 9", "1 May 2026 for 0 days", "1 May 2026 for 1 year + 2 weeks",
]


@pytest.mark.parametrize("sum_, result", RIGHT.items())
def test_right(sum_, result):
    assert work_out(sum_) == result


@pytest.mark.parametrize("sum_", REFUSED[:2] + REFUSED[3:])
def test_what_it_cannot_read_or_is_not_sure_of_is_refused(sum_):
    with pytest.raises(Unreadable):
        work_out(sum_)


def test_dates_agree_with_counting_day_by_day():
    rng, say = random.Random(1), lambda d: f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    for _ in range(2000):
        start, n = date(2020, 1, 1) + timedelta(days=rng.randrange(6000)), rng.randint(1, 400)
        end = start
        for _ in range(n):
            end += timedelta(days=1)
        assert work_out(f"{say(start)} + {n} days") == say(end) and work_out(f"{say(end)} - {n} days") == say(start)
        assert work_out(f"{say(start)} to {say(end)}") == f"{n + 1} days" and work_out(f"{say(start)} for {n + 1} days") == say(end)


RULE = "A boat may stay for four (4) weeks. At least two-thirds of the crew must agree, or 50 percent in winter. The fee is N5,000.00 and must not pass one third of pay. A master serves two years from the 1st of August. A captain needs a majority."


@pytest.mark.parametrize("sum_, missing", [
    ("5 May + 4 weeks", []), ("5 May + 6 weeks", ["6 weeks"]), ("5 May + 4 months", ["4 months"]), ("6 May + 4 weeks", ["6 may"]), ("5 May 2026 + 4 weeks", ["5 may 2026"]), ("2/3 of 18", []), ("3/4 of 18", ["3/4"]),
    ("1/2 of 18", []), ("50% of N5,000", []), ("75% of 18", ["75%"]), ("1/3 of N5,000", []), ("1 August for 2 years", []), ("majority of 18", []), ("18 x 4", []), ("18 x 7", ["7"]), ("4 weeks in days", []), ("8 + 5", ["8"])])
def test_every_number_of_a_sum_must_have_been_given(sum_, missing):
    assert unknown(sum_, plain(RULE + " My boat came on May 5th with 18 crew.")) == missing


@pytest.mark.parametrize("sum_, said, known", [
    ("1/4 of N8,000", "Four of us share a boat that costs N8,000. Sharers pay equally.", True),
    ("1/3 of N9,000", "We are three in the hut and split the N9,000.", True),
    ("1/5 of N9,000", "The N9,000 is divided equally. There are 5 junior sailors, 5 junior staff in all.", True),
    ("1/2 of 30", "The new flag needs a majority of the 30 votes.", True),
    ("1/2 of 30", "It needs a majority of the votes cast. 30 votes were cast.", True),
    ("1/4 of N8,000", "Three of us share a boat that costs N8,000.", False),                    # another number of people
    ("1/4 of N8,000", "Four of us bought a boat for N8,000.", False),                          # nobody shares
    ("1/4 of N8,000", "We share a boat for 4 weeks. It costs N8,000. See section 4(2).", False),      # four of something else
    ("1/4 of N8,000", "We share a boat, 14 of us. It costs N8,000.", False),
    ("3/4 of N8,000", "Four of us share a boat that costs N8,000.", False),
    ("1/2 of 30", "It needs a two-thirds majority of the 30 votes.", False),
    ("1/2 of 30", "It needs a majority of two-thirds of the 30 votes.", False),
    ("1/2 of 30", "It needs a majority of at least 60% of the 30 votes.", False),
    ("1/3 of 30", "The new flag needs a majority of the 30 votes.", False),
    ("1/2 of 30", "There are 30 sailors.", False)])
def test_a_share_may_follow_from_people_who_share_or_from_a_majority(sum_, said, known):
    assert (unknown(sum_, plain(said)) == []) == known


def test_a_stretch_of_days_is_read_in_both_its_dates():
    for said in ("from 14 to 30 September", "14-30 September", "14th to 30th September", "14 September to 30 September"):
        assert unknown("14 September to 30 September", plain(said)) == [] and unknown("13 September to 30 September", plain(said)) == ["13 september"]


def reader(*pieces):
    left = list(pieces)
    return lambda so_far: left.pop(0)


def test_reader_writes_the_sum_and_goes_on_from_the_result():
    seen = []
    def go_on(so_far):
        seen.append(so_far)
        return ["The limit is 4 weeks. Four weeks from 5 May is {5 May + 4 weeks =", ". 10 June is {10 June vs 2 June =", " that, so no."][len(seen) - 1]
    sources = RULE + " I came on 5 May. May I stay until 10 June?"
    text = write_answer(go_on, sources)
    assert seen[1].endswith("is {5 May + 4 weeks = 2 June}") and seen[2].endswith("{10 June vs 2 June = later than}")       # the second sum uses the first result
    assert settle(text, sources) == ("The limit is 4 weeks. Four weeks from 5 May is 2 June. 10 June is later than that, so no.", ["2 June", "later than"])


def test_a_sum_that_cannot_be_trusted_stops_the_answer():
    for piece in ("{5 May + 9 weeks =", "{5 May + a while ="):
        with pytest.raises(Unreadable):
            write_answer(reader(piece), RULE + " I came on 5 May.")
    with pytest.raises(Unreadable):
        write_answer(lambda so_far: "{18 - 4 =", RULE + " We are 18.")       # never ends
    for text in ("It is {5 May + 4 weeks = 15 May}.", "It is {5 May + 4 weeks", "It is {5 May + 4 weeks =", "It is 5 May}."):       # a result of its own, or a sum left open
        with pytest.raises(Unreadable):
            settle(text, RULE + " I came on 5 May.")


def test_the_code_check_shows_the_result_and_hides_what_it_cannot_trust():
    rule = {"id": "s:1", "doc_id": "cos-senior-2017", "section": "1.A", "page_start": 3, "lead_in": "", "text": RULE}
    source = "\n\nSource: Senior staff rules, section 1.A, page 3."
    got = check("Four weeks from 5 May is {5 May + 4 weeks = 2 June}." + source, [rule], ["I came on 5 May."])
    assert got["explanation"] == "Four weeks from 5 May is 2 June." + source and got["note"].endswith(": 2 June")
    got = check("Four weeks from 5 May is {5 May + 4 weeks = 15 May}." + source, [rule], ["I came on 5 May."])
    assert got["explanation"] == "" and "sum" in got["note"]
    assert check("You may stay four weeks." + source, [rule], ["I came on 5 May."])["note"] == ""


GIVEN = ("A boat may stay for four (4) weeks. A master serves 3 yrs, then 2 years more, and retires at 60 years. The fee is N5,000.00 or one third of pay. Ask between 14 and 30 September. "
         "I came on 5 May 2026 and there are 18 of us. In June 2022 I had 9 points.")


@pytest.mark.parametrize("said, found", [
    ("Four weeks from 5 May is 2 June.", ["2 june"]), ("You came on 5 May 2026 and may stay 4 weeks.", []), ("You came on May 5th.", []), ("That is June 2026.", ["june 2026"]), ("You had them in June 2022.", []),
    ("That is in August.", ["august"]), ("You may ask from 14 September to 30 September.", []), ("The fee is N5,000, a third of pay.", []), ("You pay N90,000.", ["n90000"]), ("One quarter of pay.", ["1/4"]), ("Staff quarters, a quarter of them.", []),
    ("A master serves three years.", []), ("He retires at 60.", []), ("He serves 5 years.", ["5 years"]), ("He serves 4 years.", ["4 years"]), ("You are 2 years short.", ["2 years short"]), ("You have 3 more years.", ["3 more years"]),
    ("One of you may ask. It is given once.", []), ("The rules give two answers and two different deadlines.", []), ("See section 14.2(b), page 77.", []), ("You need 13 votes.", ["13"]), ("There are 18 of you.", [])])
def test_a_figure_that_was_worked_out_is_found_and_a_given_one_is_not(said, found):
    assert worked_out(said, GIVEN) == found


def test_an_explanation_with_a_worked_out_date_is_not_shown():
    rule = {"id": "s:1", "doc_id": "cos-senior-2017", "section": "1.A", "page_start": 3, "lead_in": "", "text": RULE}
    source = "\n\nSource: Senior staff rules, section 1.A, page 3."
    got = check("Four weeks from 5 May is 2 June." + source, [rule], ["I came on 5 May."])
    assert got["explanation"] == "" and "work it out" in got["note"]
    assert check("A boat may stay four weeks from 5 May." + source, [rule], ["I came on 5 May."]) == {"explanation": "A boat may stay four weeks from 5 May." + source, "note": ""}


@pytest.mark.parametrize("said, left", [
    ("No. A boat may stay 4 weeks.", "A boat may stay 4 weeks."), ("Not yet. A master serves 3 years.", "A master serves 3 years."),
    ("Yes, you may stay. A boat may stay 4 weeks.", "A boat may stay 4 weeks."), ("Yes, you may stay.", ""), ("No.", ""),
    ("No. A boat may stay 4 weeks, so you are too late. Ask the harbour master.", "A boat may stay 4 weeks. Ask the harbour master."),
    ("No. You need 3 years, and you have only 2.", "You need 3 years."), ("Yes. It may stay 4 weeks. So you are in time.", "It may stay 4 weeks."),
    ("No. The fee is N5,000.00, and you must pay it at the gate.", "The fee is N5,000.00, and you must pay it at the gate."),
    ("No. You have 2 weeks left, so you may not stay.", ""), ("Yes. You are late, so you must pay. The fee is N5,000.", "The fee is N5,000."), ("No. You need 3 years, so you have 1 more year.", "You need 3 years."),
    ("Yes. Dock early so that others can pass.", "Dock early so that others can pass."), ("Notice is 4 weeks.", "Notice is 4 weeks."), ("Nobody may stay 4 weeks.", "Nobody may stay 4 weeks.")])
def test_yes_or_no_and_what_is_concluded_from_it_are_left_out(said, left):
    assert no_verdict(said) == left


def test_yes_or_no_is_left_out_only_if_the_question_holds_a_figure():
    rule = {"id": "s:1", "doc_id": "cos-senior-2017", "section": "1.A", "page_start": 3, "lead_in": "", "text": RULE}
    source = "\n\nSource: Senior staff rules, section 1.A, page 3."
    said = "No. A boat may stay four weeks." + source
    assert check(said, [rule], ["May my boat stay for 3 weeks?"]) == {"explanation": "A boat may stay four weeks." + source, "note": COMPARE}
    assert check(said, [rule], ["I came in June.", "May it stay?"])["note"] == COMPARE
    assert check(said, [rule], ["May one of us stay for ever, under section 1.A?"]) == {"explanation": said, "note": ""}
    assert check("Yes, it may." + source, [rule], ["May my boat stay for 3 weeks?"]) == {"explanation": "", "note": COMPARE}
    assert [has_figure(q) for q in ("For one month?", "For two weeks?", "From 5 May?", "May I?", "Since June?", "As CONTISS 07?", "Is one enough?")] == [True, True, True, False, True, False, False]


def test_numbers_in_a_text():
    assert numbers_in("Pay N5,000.00 within four weeks") == {"5000", "4"} and numbers_in("No boats here") == set()
