"""Splitting the other documents, on invented pages."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from clauses import Row
import more_clauses
from more_clauses import ai_policy, compare, finish, pg_regulations, records, split


def line(text, page=2, x=72, bold=False):
    return Row(page, x, text, bold, 5, 0)


def words(rows):
    return sorted(w for r in rows for w in r.text.split())


POLICY = [line("Policy on Kites", 1, bold=True), line("Kite: A toy on a string", bold=True), line("that flies.")] + \
         [t for n in range(1, 12) for t in (line(f"{n}. Rule about item {n}", n + 2, bold=True), line(f"Item {n} is red.", n + 2), line("Page 3 of 9", n + 2, 490, True))] + \
         [line("Bibliography", 14, bold=True), line("1. A book.", 14)]


def test_sections_past_nine_are_found_and_no_word_is_lost():
    clauses, structure = split(POLICY, ai_policy(), re.compile(r"^Page \d+ of 9$"))
    labels = [c["section"] for c in clauses]
    assert labels == ["front", "Definitions (Kite)"] + [str(n) for n in range(1, 12)] + ["Bibliography"]
    assert words(POLICY) == sorted([w for c in clauses for w in c["text"].split()] + [w for r in structure for w in r.text.split()])
    assert len(structure) == 11 and clauses[0]["kind"] == "front" and clauses[1]["kind"] == "clause"
    assert clauses[3]["page_start"] == 4 and clauses[3]["section_title"] == "Rule about item 2"


def test_a_part_keeps_the_title_above_it_and_numbers_inside_the_text_are_not_sections():
    rows = [line("1. The Kite Board", 6, 108, True), line("There is a board.", 6), line("a. Members", 6, 180, True), line("3 people.", 6),
            line("h. Who may join", 7, 180, True), line("a. Beginners", 7, 113, True), line("Anyone.", 7),
            line("10. How to apply", 7, 108, True), line("3 letters are needed.", 7), line("30. A stray bold number", 7, 108, True)]
    clauses, _ = split(rows, pg_regulations())
    assert [c["section"] for c in clauses] == ["1", "1(a)", "1(h)", "1(h)(a)", "10"]
    assert clauses[1]["chapter_title"] == "The Kite Board" and clauses[3]["section_title"] == "Admission Requirements: Beginners"
    assert "stray" in clauses[-1]["text"]


def test_samples_are_marked_and_a_label_that_has_gone_stops_the_run():
    clauses, _ = split(POLICY, ai_policy())
    finish(clauses, {"3"}, {"Bibliography"}, {"5": ("4(h)", "4")})
    by = {c["section"]: c for c in clauses}
    assert by["3"]["kind"] == "sample" and by["Bibliography"]["kind"] == "front" and by["4(h)"]["lead_in"] == by["4"]["text"]
    with pytest.raises(ValueError):
        finish(clauses, {"99"})


def test_every_record_says_it_is_unchecked_and_carries_the_label():
    clauses, _ = split(POLICY, ai_policy())
    doc = {"doc_id": "policy-ai", "version": "undated", "staff_group": "all", "in_force": "unconfirmed"}
    out = records(doc, clauses)
    assert all(r["label"] == "Senate approval not shown" and not r["checked_by_ai"] and not r["checked_by_person"] for r in out)


def test_items_under_a_long_text_keep_the_sentence_that_brings_them_in():
    rows = [line("1. Kites", bold=True)] + [line("Kites are flown by crews at noon on most days of the week when the wind is fair.") for _ in range(10)] + \
           [line("The following are not allowed:"), line("i. Flying at night."), line("ii. " + "Flying near the harbour wall in a strong wind. " * 25)]
    clauses, _ = split(rows, ai_policy())
    assert clauses[1]["section"] == "1(i)" and clauses[1]["lead_in"] == ""
    finish(clauses)
    assert [c["lead_in"] for c in clauses[1:]] == ["The following are not allowed:"] * 2


def test_a_title_alone_is_a_heading_and_is_not_shown():
    rows = [line("1. Kites", bold=True), line("a. " + "Fly them high in the morning. " * 40), line("b. " + "Bring them down by noon each day. " * 40)]
    clauses, _ = split(rows, ai_policy())
    assert [(c["section"], c["kind"]) for c in clauses] == [("1", "heading"), ("1(a)", "clause"), ("1(b)", "clause")]


def test_a_skipped_part_stops_the_run_and_the_part_not_in_bold_is_found():
    start = [line("1. Kites", 6, 108, True)] + [line(f"{n}. Title {n}", 7, 108, True) for n in range(10, 61)]
    parts = [line(f"{c}. Part {c}", 8, 108, True) for c in "abcdefghijk"]
    clauses, _ = split(start + parts + [line("l. Chapter Three", 9, 108), line("m. Part m", 9, 108, True)], pg_regulations())
    assert [c["section"] for c in clauses][-2:] == ["60(l)", "60(m)"]
    with pytest.raises(ValueError):
        split(start + parts + [line("m. Part m", 9, 108, True)], pg_regulations())


def test_a_lost_word_or_a_different_number_is_reported(monkeypatch):
    rows = [line("Pay 50 bells", 1), line("by noon", 1)]
    clause = {"text": "Pay 50 bells\nby noon"}
    monkeypatch.setattr(more_clauses, "poppler_pages", lambda pdf, n: ["Pay 50 bells by noon"])
    assert compare("x", rows, [clause], []) == (True, [])
    assert compare("x", rows, [{"text": "Pay 50 bells by"}], [])[0] is False
    monkeypatch.setattr(more_clauses, "poppler_pages", lambda pdf, n: ["Pay 60 bells by noon"])
    assert compare("x", rows, [clause], [])[1][0][0] == 1


def test_reference_parts_are_found_without_bold_and_a_part_with_its_own_title_takes_no_lead_in():
    start = [line("1. Kites", 6, 108, True)] + [line("Crews fly kites at noon on most days of the week when the wind is fair.", 6) for _ in range(12)] + \
            [line("The crews are arranged as below:", 6), line("a. The Captain", 6, 180, True), line("sails.", 6)]
    rest = [line(f"{n}. Title {n}", 7, 108, True) for n in range(10, 62)] + [line("a. Ropes", 8, 90, True), line("b. Bells", 8, 72), line("a Hot day", 8, 180), line("c Masts", 9, 108)]
    clauses, _ = split(start + rest, pg_regulations())
    finish(clauses)
    assert [c["section"] for c in clauses][-4:] == ["61", "61(a)", "61(b)", "61(c)"]
    assert next(c for c in clauses if c["section"] == "1(a)")["lead_in"] == ""
