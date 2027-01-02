"""The manager, the graph and the fixed steps, on invented rules. Nothing is sent: a stand-in plays DeepSeek."""
import json
import os
import time

import pytest

import steps
from graph import WHICH, build
from manager import INSTRUCTIONS, Manager, Trouble, post, read_reply
from prompts import name


def rule(n, text, book="cos-senior-2017", **kw):
    return {"id": f"x:{n}", "doc_id": book, "section": f"{n}.A", "page_start": n, "lead_in": "", "kind": "clause", "text": text, **kw}


RULES = [rule(n, f"Boat number {n} leaves at {n + 30} minutes past.") for n in range(1, 31)]


@pytest.fixture(autouse=True)
def nothing_is_sent(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: pytest.fail("a test must not call the API"))


def run(*replies, reader=None, found=RULES[:25], again=lambda text: RULES[25:], turns=("When does the boat leave?",), **kw):
    """Play the replies one after the other. Returns the last state and what was sent."""
    sent, left = [], list(replies)

    def send(body, seconds):
        sent.append((json.loads(json.dumps(body)), seconds))
        reply = left.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return {"choices": [{"message": {"content": reply if isinstance(reply, str) else json.dumps(reply)}}], "usage": {}}
    app = build(lambda turns: list(found), again, reader, lambda: Manager(send), **kw)
    return app.invoke({"turns": list(turns)}), sent


ids = lambda got: [r["id"] for r in got["rules"]]
FIXED = [r["id"] for r in RULES[:8]]


def test_its_picks_come_first_and_the_search_fills_up_to_eight():
    got, sent = run({"rules": [12, 3], "ask_group": False})
    assert ids(got) == ["x:12", "x:3", "x:1", "x:2", "x:4", "x:5", "x:6", "x:7"] and got["by"] == "manager"
    assert len(sent) == 1 and "[20]" in sent[0][0]["messages"][1]["content"] and "[21]" not in sent[0][0]["messages"][1]["content"]


def test_it_may_search_again_once_and_then_must_pick():
    asked = []
    got, sent = run({"search": ["ferry times", "sailing", "third"]}, {"rules": [21], "ask_group": False}, again=lambda t: asked.append(t) or RULES[18:28])
    assert asked == ["ferry times", "sailing"]
    assert ids(got)[0] == "x:21" and got["by"] == "manager" and len(sent) == 2
    assert "[21]" in sent[1][0]["messages"][-1]["content"] and "[20]" not in sent[1][0]["messages"][-1]["content"]      # only what is new, numbered on
    got, sent = run({"search": ["a"]}, {"search": ["b"]})
    assert ids(got) == FIXED and got["by"] == "fixed steps" and len(sent) == 2


def test_made_up_numbers_are_thrown_away():
    got, _ = run({"rules": [99, 0, -1, "2", True, 5, 5], "ask_group": False})
    assert ids(got)[:2] == ["x:5", "x:1"] and len(ids(got)) == 8


@pytest.mark.parametrize("reply", [Trouble("too slow"), "   ", "[1]", "null", {"rules": "1"}, {"answer": "Leave is 14 days"}])
def test_any_trouble_gives_the_fixed_steps(reply):
    got, _ = run(reply)
    alone = steps.answer(["q"], lambda turns: RULES[:25])
    assert ids(got) == FIXED and got["by"] == "fixed steps" and got["trouble"] and got["cards"] == alone["cards"]


def test_trouble_in_the_second_call_too():
    got, _ = run({"search": ["a"]}, Trouble("too slow"))
    assert ids(got) == FIXED and got["by"] == "fixed steps"


def test_nothing_found_does_not_call_deepseek():
    got, sent = run(found=[])
    assert not sent and got["cards"] == [] and got["trouble"] == "nothing found"


def test_the_time_left_is_counted_from_the_question():
    now = iter([100.0, 103.0, 106.5])
    _, sent = run({"search": ["a"]}, {"rules": [1]}, clock=lambda: next(now))
    assert [s for _, s in sent] == [5.0, 1.5]


def test_a_slow_reply_is_cut_off(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "not-a-key")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: time.sleep(2))
    began = time.monotonic()
    with pytest.raises(Trouble, match="too slow"):
        post({}, 0.1)
    assert time.monotonic() - began < 1
    monkeypatch.delenv("DEEPSEEK_API_KEY")
    with pytest.raises(Trouble, match="no key"):
        post({}, 1)


def test_senior_or_junior_is_asked_in_our_words_and_the_cards_are_still_shown():
    got, _ = run({"rules": [2], "ask_group": True}, reader=lambda rules, turns: pytest.fail("nothing to explain yet"))
    assert got["ask"] == WHICH and len(got["cards"]) == 8


def test_reader_gets_the_users_own_words_and_the_rules_that_are_shown():
    seen = []
    got, _ = run({"search": ["sailing times"]}, {"rules": [4]}, turns=["Hello", "When does boat 4 leave?"],
                 reader=lambda rules, turns: seen.append((rules, turns)) or f"At 34 minutes past.\n\nSource: {name(RULES[3])}.")
    assert seen[0][1] == ["Hello", "When does boat 4 leave?"] and seen[0][0] == got["rules"]
    assert got["explanation"].startswith("At 34") and got["note"] == ""


def test_the_code_check():
    named = lambda body, r=RULES[0]: f"{body}\n\nSource: {name(r)}."
    look = lambda text: steps.check(text, RULES[:3], ["I have 2 bags"])
    assert look(named("It leaves at 31 past, with your two bags."))["note"] == ""
    assert look(named("It leaves at 45 past.")) == {"explanation": "", "note": steps.HIDDEN_FIGURE}
    assert look(named("It leaves at 31 past.", RULES[9])) == {"explanation": "", "note": steps.HIDDEN}
    assert look("It leaves at 31 past.") == {"explanation": "", "note": steps.NOT_COVERED}
    assert look("Are you crew?")["explanation"] == "Are you crew?"
    assert look("") == {"explanation": "", "note": steps.NO_READER}


def test_a_card_holds_the_exact_words_and_the_status():
    c = steps.card(rule(3, "Ropes  must\nbe dry.", lead_in="On deck:", label="old"))
    assert c["text"] == "Ropes  must\nbe dry." and c["comes_under"] == "On deck:" and c["label"] == "old" and c["status"] == steps.STATUS
    assert c["link"].startswith("https://") and c["link"].endswith("#page=3")


def test_replies():
    assert read_reply('{"search": ["a", "a", " "]}', 5, True) == {"search": ["a"]}
    assert read_reply('{"rules": [1], "search": ["a"]}', 5, True) == {"rules": [1], "ask_group": False}
    with pytest.raises(Trouble):
        read_reply('{"search": ["a"]}', 5, False)
    assert "json" in INSTRUCTIONS       # DeepSeek needs the word, or it refuses the json form


def test_nothing_is_kept_or_traced():
    assert os.environ["LANGSMITH_TRACING"] == os.environ["LANGCHAIN_TRACING_V2"] == "false"
    from langsmith.utils import tracing_is_enabled
    assert not tracing_is_enabled()
    assert build(lambda t: [], lambda t: []).checkpointer is None
