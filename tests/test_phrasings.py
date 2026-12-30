"""Everyday phrasings, on invented rules. Nothing is sent anywhere."""
import json
from datetime import datetime, timezone

import numpy as np
import pytest

import phrasings
from phrasings import INVENTED, best_of, choose, dear, order, read_reply, share, shown_to_writer, sift, stamp, written

RULE = INVENTED[0]


@pytest.fixture(autouse=True)
def nothing_is_sent(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: pytest.fail("a test must not call the API"))


def test_bad_phrasings_are_thrown_out():
    good, out = sift(["What if my boat stays too long?", "what if my boat stays too long", " ", "Do I pay after 9 hours?", "Do I pay after six hours?"], RULE)
    assert good == ["What if my boat stays too long?", "Do I pay after six hours?"]
    assert out == ["a repeat", "empty", "a number that is not in the rule"]


def test_only_a_whole_reply_counts():
    five = ["a", "b", "c", "d", "e"]
    assert read_reply(json.dumps({"questions": five})) == five
    for bad in ("   ", "[]", "null", '{"questions": "a"}', json.dumps({"questions": five[:4]}), json.dumps({"questions": [1, 2, 3, 4, 5]}), '{"questions": ["a"'):
        assert read_reply(bad) is None


def test_the_writer_sees_the_rule_and_the_words_it_depends_on():
    assert "Comes under: The following shall be prohibited:" in shown_to_writer(INVENTED[1])
    assert "Comes under" not in shown_to_writer(RULE) and "invented:1" not in shown_to_writer(RULE)


def test_a_changed_rule_or_instruction_is_written_again(tmp_path, monkeypatch):
    monkeypatch.setattr(phrasings, "OUT", tmp_path)
    assert written([RULE]) == {}
    (tmp_path / "raw.jsonl").write_text(json.dumps({"id": RULE["id"], "stamp": stamp(RULE)}) + "\n", encoding="utf-8")
    assert list(written([RULE])) == [RULE["id"]]
    assert written([{**RULE, "text": "Boats may stay."}]) == {}
    monkeypatch.setattr(phrasings, "INSTRUCTIONS", "Other words")
    assert written([RULE]) == {}


def test_the_dear_hours():
    at = lambda day, hour: datetime(2026, 12, day, hour, tzinfo=timezone.utc)      # 30 December 2026 is a Wednesday
    assert [dear(at(30, h)) for h in (0, 1, 3, 4, 5, 6, 9, 10)] == [False, True, True, False, False, True, True, False]
    assert not dear(at(27, 8))


def test_a_rule_counts_by_its_nearest_phrasing():
    own = np.array([0.5, 0.4, 0.3])
    near = best_of(own, np.array([0.1, 0.9, 0.2]), np.array([0, 2, 2]))
    assert near.tolist() == [0.5, 0.4, 0.9] and own.tolist() == [0.5, 0.4, 0.3]
    assert order([], near) == [2, 0, 1]


def test_every_needed_rule_must_be_shown_and_a_setting_must_add_enough():
    assert share([["a", "b"], ["a", "b"]], [["a"], ["a", "b"]], 1) == 0.5
    assert choose({"words": 0.01, "meaning": 0.009, "both": 0.03}) == ["words", "both"]
    assert choose({"words": 0, "meaning": 0, "both": 0}) == []
