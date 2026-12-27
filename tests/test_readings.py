"""Comparing two readings of a scanned page, on invented text."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from compare_readings import apply, differences, is_slip
from read_scans import text_of


def pairs(first, second):
    return [(ours, other) for _, _, ours, other in differences(first, second)]


def test_layout_and_capitals_do_not_count_but_numbers_and_small_words_do():
    assert pairs("Kites may flyat noon.\nBring 50 bells", "KITES may fly\nat noon.  Bring 50 bells.") == []
    assert pairs("Kites may not fly at 15 metres", "Kites may fly at 16 metres") == [("", "not"), ("16", "15")]
    assert pairs("a fee of 2.5%", "a fee of 25%") == [("25%", "2.5%")]


def test_a_note_that_only_stands_elsewhere_is_not_a_difference():
    assert pairs("Margin note here\nThe crew sails.", "The crew sails.\nMargin note here") == []


def test_the_judges_words_go_in_and_doubtful_ones_are_marked():
    second = "Kites may fly at 16 metres on Sunday[?] only"
    s, e, *_ = differences("Kites may fly at 15 metres on Sunday only", second.replace("[?]", "   "))[0]
    assert apply(second, [(s, e, "15", True)]) == "Kites may fly at 15 metres on ⟦Sunday⟧ only"
    assert "at ⟦15⟧ metres" in apply(second, [(s, e, "15", False)])
    place = differences("Kites may not fly", "Kites may fly")[0]
    assert apply("Kites may fly", [(place[0], place[1], "not", True)]) == "Kites may not fly"


def test_a_number_and_its_title_side_by_side_make_one_line():
    def box(x, y):
        return [[x, y], [x + 50, y], [x + 50, y + 10], [x, y + 10]]
    assert text_of([{"text": "Kites", "box": box(60, 0)}, {"text": "3.", "box": box(0, 3)}, {"text": "They fly.", "box": box(0, 20)}]) == "3.  Kites\nThey fly."


def test_only_a_misread_that_is_no_word_is_settled_without_the_judge():
    known = {"council", "shall", "may", "not", "now", "form", "from"}
    assert is_slip("Council", "Coumcil.", known) and is_slip("Council shall", "Councilshal", known)
    for second, first in (("from", "form"), ("not", "now"), ("Council", ""), ("(e)", "(a)"), ("15", "I5"), ("Kouncil", "Coumcil"), ("", "not")):
        assert not is_slip(second, first, known)


def test_planted_items_have_two_wrong_choices_and_the_judge_must_read_the_page():
    import pytest

    from scan_judge import build, mark
    text = " ".join(f"Crew {n} shall sail by noon or at {n + 20} bells ." for n in range(40))
    found = [{"n": 1, "page": "p01", "start": 0, "end": 4, "second": "Crew", "first": "Crow", "slip": False, "before": "", "after": " 0 shall"},
             {"n": 2, "page": "p01", "start": 5, "end": 6, "second": "0", "first": "O", "slip": True, "before": "", "after": ""}]
    items, key = build({"p01": text}, found)
    planted = [k for k, v in key.items() if v["printed"]]
    assert len(items) == 21 and len(planted) == 20 and "printed" not in items[0] and "n" not in items[0]
    assert all(key[str(i["id"])]["printed"] not in i["choices"] for i in items if str(i["id"]) in planted)
    honest = {k: {"right": v["printed"] or "Crew", "sure": True} for k, v in key.items()}
    assert mark(key, honest) == (planted, planted, {"1": {"right": "Crew", "sure": True}})
    lazy = {str(i["id"]): {"right": i["choices"][0], "sure": True} for i in items}
    assert mark(key, lazy)[0] == []
    with pytest.raises(ValueError):
        mark(key, {})


def test_a_doubt_is_settled_only_where_it_stands():
    import pytest

    from compare_readings import settle
    assert settle("ring ⟦5O⟧ bells", "p02", [["p02", "⟦5O⟧", "50"], ["p03", "⟦x⟧", "y"]]) == "ring 50 bells"
    for wrong in ("⟦51⟧", "bells"):
        with pytest.raises(ValueError):
            settle("ring ⟦5O⟧ bells", "p02", [["p02", wrong, "50"]])
