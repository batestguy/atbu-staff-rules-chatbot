"""Putting the examples in their new form into the training set, on invented rules."""
import pytest

from prompts import with_source
from reader_sets import messages
from sum_sets import answers, asked, sums_hold, swap
from sums import Unreadable
from test_reader_sets import CLAUSES

IDS = sorted(CLAUSES)[:3]
OLD = {"clauses": IDS[:1], "questions": ["I came on 5 May for 4 weeks. When must I go?"], "was": ["Four weeks from 5 May is 2 June."], "answers": ["Four weeks from 5 May is {5 May + 4 weeks = 2 June}."]}
TWO = {"clauses": IDS[:1], "questions": ["May I stay?", "I came on 5 May."], "was": ["Since when?", "Then until 2 June."], "answers": ["Since when?", "Then until {5 May + 4 weeks = 2 June}."]}


def row(record, said="was", questions=None):
    return {"messages": messages({"rules": IDS, "questions": questions or record["questions"], "answers": [with_source(a, [CLAUSES[i] for i in record["clauses"]]) for a in record[said]]}, CLAUSES)}


def test_an_old_answer_is_replaced_where_it_stands_and_nothing_else_changes():
    other = row(OLD, questions=["Something else?"])
    rows, seen, missing = swap([other, row(OLD), row(TWO)], [OLD, TWO], [], CLAUSES)
    assert rows == [other, row(OLD, "answers"), row(TWO, "answers")] and not any(missing.values()) and sum(seen["changed"].values()) == 2
    assert asked(rows[2]) == tuple(TWO["questions"]) and answers(rows[1])[0].startswith(OLD["answers"][0]) and "Source: " in answers(rows[1])[0]


def test_a_decline_to_the_same_question_stays():
    decline = {"messages": messages({"rules": IDS, "questions": OLD["questions"], "answers": ["The rules shown do not say."]}, CLAUSES)}
    rows, _, _ = swap([row(OLD), decline], [], [OLD], CLAUSES)
    assert rows == [decline]


def test_what_is_not_found_is_named_and_none_both_changes_and_leaves():
    _, _, missing = swap([row(OLD)], [TWO], [{**OLD, "was": ["Another answer."]}], CLAUSES)
    assert len(missing["changed"]) == len(missing["gone"]) == 1
    with pytest.raises(ValueError):
        swap([row(OLD)], [OLD], [OLD], CLAUSES)


def test_a_sum_must_follow_from_what_reader_is_shown():
    assert sums_hold(row(OLD, "answers")) == 1 and sums_hold(row(OLD)) == 0
    with pytest.raises(Unreadable):
        sums_hold(row({**OLD, "answers": ["It is {5 May + 9 weeks = 7 July}."]}, "answers"))
