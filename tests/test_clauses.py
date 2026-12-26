"""The splitter, tested on a small PDF of invented rules (not from ATBU or any real university)."""
import sys
from pathlib import Path

import pymupdf
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import clauses as c


def line(page, y, *pieces):
    for x, text, bold, *size in pieces:
        page.insert_text((x, y), text, fontname="hebo" if bold else "helv", fontsize=size[0] if size else 11)


@pytest.fixture
def pdf(tmp_path):
    doc = pymupdf.open()
    p = doc.new_page()
    line(p, 40, (500, "1", 0))
    line(p, 80, (280, "CHAPTER 1", 1))
    line(p, 100, (240, "1. LEAVE", 1))
    line(p, 130, (108, "A.", 1), (140, "Leave Year", 1))
    line(p, 145, (140, "The leave year is the calendar year.", 0))
    line(p, 170, (108, "B.", 1), (140, "Examination Leave", 1))
    line(p, 185, (140, "Leave may be granted provided that:", 0))
    line(p, 200, (140, "(a) the course is approved " + "and useful " * 5, 0))
    line(p, 215, (140, "(b) the staff has served 5 years.", 0))
    line(p, 240, (108, "D.", 1), (140, "Wrongly Lettered", 1))
    line(p, 255, (140, "A member of staff with a 2", 0))
    p = doc.new_page()
    line(p, 40, (500, "2", 0))
    line(p, 80, (138, "E.", 1), (170, "Set Too Far Right", 1))
    line(p, 95, (108, "A member may travel.", 0))
    line(p, 110, (140, "Grade", 0), (300, "Days", 0), (585, "past the edge 77", 0))
    path = tmp_path / "rules.pdf"
    doc.save(path)
    return path


def split(pdf):
    rows = c.read_rows(pdf)
    return rows, *c.split_document(rows)


def test_sections_are_found_with_page_numbers(pdf):
    _, clauses, _, notes = split(pdf)
    assert [(x["section"], x["page_start"]) for x in clauses] == [("1.A", 1), ("1.B", 1), ("1.D", 1), ("1.E", 2)]
    assert clauses[0]["chapter_title"] == "LEAVE" and clauses[0]["section_title"] == "Leave Year"
    assert any("section D is printed where C was expected" in n for n in notes)


def test_no_word_is_lost_and_a_lost_word_is_noticed(pdf):
    rows, clauses, structure, _ = split(pdf)
    assert c.check_document(pdf, rows, clauses, structure)[0]
    clauses[1]["text"] = clauses[1]["text"].replace("5 years", "years")
    assert not c.check_document(pdf, rows, clauses, structure)[0]


def test_text_past_the_page_edge_is_kept(pdf):
    rows, clauses, structure, _ = split(pdf)
    assert "past the edge 77" in c.text_of(rows)
    assert [x["section"] for x in clauses if x["off_page"]] == ["1.E"]
    assert [page for page, _ in c.check_document(pdf, rows, clauses, structure)[1]] == [2]


def test_long_section_is_split_and_items_keep_their_lead_in(pdf, monkeypatch):
    monkeypatch.setattr(c, "MAX_CHARS", 80)
    _, clauses, _, _ = split(pdf)
    item = next(x for x in clauses if x["section"] == "1.B(b)")
    assert item["text"] == "(b) the staff has served 5 years."
    assert "provided that:" in item["lead_in"]


@pytest.mark.parametrize("text,expected", [
    ("(a) x", [("(x)a", 1)]), ("iv. x", [("x.i", 4)]), ("(3) x", [("(x)1", 3)]), ("A member", []), ("10% of", [])])
def test_item_markers(text, expected):
    row = c.Row(1, 140, text, False, 5, 0)
    got = [(s, v) for s, v in c.item_marker(row)]
    assert [v for _, v in got] == [v for _, v in expected]


def test_raised_digit_is_not_joined_into_a_larger_number(tmp_path):
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_htmlbox(pymupdf.Rect(100, 100, 400, 200), "<p>a degree with 2<sup>1</sup> or better</p>")
    doc.save(tmp_path / "s.pdf")
    text = c.text_of(c.read_rows(tmp_path / "s.pdf"))
    assert "21" not in text
