"""The number examples as Reader's training rows, on invented rules."""
import random

from number_sets import rows_for, wanted
from test_reader_sets import CLAUSES, CLOSE, IDS, no, record


def test_every_example_keeps_its_rule_and_a_decline_shows_neither_it_nor_its_twin():
    records = [record(n, sort="sum", q=f"Senior question {n}?") for n in range(30)]
    answers, declines = rows_for(records, [IDS] * 30, CLAUSES, CLOSE, no, random.Random(1), 10)
    assert len(answers) == 30 and len(declines) == 10 and all(a["needed"] == r["clauses"] and set(a["needed"]) <= set(a["rules"]) for a, r in zip(answers, records))
    for d in declines:
        n = d["questions"][0].split()[-1].rstrip("?")
        assert d["kind"] == "declined" and not {f"s:{n}", f"j:{n}"} & set(d["rules"])


def test_declines_are_one_in_six():
    assert wanted(300) == 60
