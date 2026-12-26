"""Merging the owner's marks, on invented clauses."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from merge_checks import merge
from review_page import stamp


def records():
    return [{"id": i, "text": "Leave is 5 days.", "off_page": i == "cut", "checked_by_person": i == "old"}
            for i in ("good", "bad", "cut", "old", "note_only")]


def test_only_visible_clauses_marked_right_count_as_checked():
    r = records()
    marks = {"good": {"result": "right"}, "bad": {"result": "wrong", "note": "6"}, "cut": {"result": "right"},
             "note_only": {"note": "unsure"}}
    assert merge(r, marks) == (["bad"], ["cut"])
    assert [x["id"] for x in r if x["checked_by_person"]] == ["good"]


def test_marks_for_a_missing_clause_are_refused():
    with pytest.raises(ValueError):
        merge(records(), {"gone": {"result": "right"}})


def test_stamp_ignores_checks_but_not_wording():
    a, b = records(), records()
    b[0]["checked_by_person"] = True
    assert stamp(a) == stamp(b)
    b[0]["text"] = "Leave is 6 days."
    assert stamp(a) != stamp(b)
