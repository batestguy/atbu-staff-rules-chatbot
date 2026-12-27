"""Splitting the scanned documents. The rules here are invented."""
import pytest

from more_clauses import split
from scan_clauses import HEADINGS, booklet_order, finish, passed_over, rows_of

KNOWN = {"harbour", "vice", "captain", "the", "crew", "wind"}


def clauses_of(doc, texts):
    rows, structure, sheets = rows_of(doc, texts, KNOWN)
    clauses, _ = split(rows, HEADINGS[doc]())
    finish(doc, clauses, sheets)
    return {c["section"]: c for c in clauses}, [r.text for r in structure]


def body(*lines):
    return "\n\n".join(lines) + "\n"


def test_words_cut_at_a_line_end_are_joined_and_real_hyphens_stay():
    rows, _, _ = rows_of("policy-ip", {"p10": "Leave the har-\nbour with the Vice-\nCaptain at noon", "p11": "in fair wi-", "p12": "nd only"}, KNOWN)
    assert [r.text for r in rows] == ["Leave the harbour", "with the Vice-Captain", "at noon", "in fair wind", "only"]


def test_page_heads_and_numbers_are_taken_off_only_at_the_edge():
    found, off = clauses_of("policy-research-ethics", {"p06": "ATBU Research Ethics Policy and Procedures\n1.0 Kites\n\n1.1 Ropes\nTie\n40\nropes.\n\n⟦02⟧"})
    assert off == ["ATBU Research Ethics Policy and Procedures", "⟦02⟧"]
    assert found["1.1"]["text"] == "1.1 Ropes\nTie\n40\nropes." and not found["1.1"]["doubtful"] and found["1.0"]["kind"] == "heading"


def test_the_act_goes_on_after_a_title_that_ends_in_etc_and_numbers_its_second_24_as_27():
    sections = [f"{n}. Title {n}\n\nCrews shall sail." for n in range(1, 24)] + ["24. Appointment of sailors, etc.\n\nThey may be appointed.", "25. Bells\n\nRing.", "26. Ropes\n\nTie."]
    text = body("An Act to fly kites.", *sections, "Rest of the kites", "24. Seals\n\nA seal is kept.", "25. Interpretation\n\n(1) In this Act—\n“kite” means a toy;\n“rope” means a line.\n(2) Bells ring.",
                "SCHEDULES")
    found, off = clauses_of("laws-establishment", {"p02": text, "p17": body("FIRST SCHEDULE", "[Section 2.]", "Officers", "1. The Captain", "The captain sails.")})
    assert {"24", "26", "27 (printed as 24)", "28 (printed as 25)(2)", "First Schedule 1"} <= set(found)
    assert found["28 (printed as 25), kite"]["lead_in"].endswith("In this Act—") and found["28 (printed as 25)"]["kind"] == "heading"
    assert sorted(off) == ["Rest of the kites", "SCHEDULES"] and found["First Schedule 1"]["chapter_title"] == "Officers"


def test_numbered_rules_carry_the_rule_above_them_and_a_note_for_deletion_is_set_aside():
    parts = ["1.0 ROPES", "1.1 Tie.", "2.0 BELLS", "2.1 Ring.", "3.0 LIST", "3.1 Kites;", "4.0 TERMS AND\nWORDS", "4.1 Kite means a toy.", "4.2 Rope means a line.", "4.3 Bell means a gong. (Expunge)",
             "4.4 For crews the following shall apply.", "4.4.1 They sail.", "4.4.2 They rest, see\n4.1. The rest follows."]
    found, _ = clauses_of("policy-ip", {"p10": body(*parts)})
    assert found["4.4.2"]["lead_in"] == "4.4 For crews the following shall apply." and (found["4.4.2"]["chapter_title"], found["4.4.2"]["section_title"]) == ("", "TERMS AND WORDS")
    assert [s for s, c in found.items() if c["doubtful"]] == ["4.3"] and "3.1" not in found
    assert passed_over(list(found.values())) == ["3.0: 3.1 Kites;", "4.4.2: 4.1. The rest follows."]


def test_a_word_in_doubt_sets_its_clause_and_the_items_under_it_aside():
    found, _ = clauses_of("policy-ip", {"p10": body("1.0 ROPES", "1.1 Pay ⟦50⟧ bells:", "1.1.1 at noon", "1.2 Tie.")})
    assert {s: c["doubtful"] for s, c in found.items()} == {"1.0": False, "1.1": True, "1.1.1": True, "1.2": False}


def test_booklet_pages_are_put_in_reading_order_and_checked_against_the_printed_numbers():
    order = booklet_order({"p01a": "", "p01b": "cover", "p02a": "pg. 6", "p02b": "", "p03a": "pg. 2", "p03b": "", "p04a": "", "p04b": "pg. 3"})
    assert sorted(order, key=order.get) == ["p01b", "p02b", "p03a", "p04b", "p04a", "p03b", "p02a", "p01a"]
    with pytest.raises(ValueError):
        booklet_order({"p01a": "", "p01b": "", "p02a": "pg. 5", "p02b": ""})


def test_a_missing_number_in_the_booklet_stops_the_run():
    heading = HEADINGS["policy-ict"]()
    rows, _, _ = rows_of("policy-ip", {"p13": body("SECTION ONE", "1.1 Kites", "1.1.1 Red kites", "1.4 Ropes")}, KNOWN)
    with pytest.raises(ValueError):
        [heading(r) for r in rows]
