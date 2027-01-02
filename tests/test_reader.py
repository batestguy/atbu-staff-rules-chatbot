"""Reader's side of the connection, with invented rules and a made-up engine: nothing is loaded and nothing is sent."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import steps
from prompts import READER, name, with_rules
from reader import LONGEST, Reader, TooLong, messages, spread


def rule(n, text):
    return {"id": f"r{n}", "doc_id": "cos-senior-2017", "section": str(n), "page_start": n, "kind": "clause", "text": text, "lead_in": ""}


RULES = [rule(n, f"Boat {n} leaves at {n + 30} minutes past.") for n in range(1, 9)]


def reply(text, reason="stop"):
    return {"choices": [{"message": {"content": text}, "finish_reason": reason}], "timings": {"prompt_n": 5, "prompt_ms": 100, "predicted_n": 2, "predicted_ms": 200}}


def play(*replies):
    left, sent = list(replies), []

    def send(body, seconds):
        sent.append((json.loads(json.dumps(body)), seconds))
        got = left.pop(0)
        if isinstance(got, Exception):
            raise got
        return got
    return Reader(send=send), sent


def test_the_prompt_is_the_one_it_was_trained_on():
    assert messages(RULES, ["When does boat 2 leave?"]) == [{"role": "system", "content": READER}, {"role": "user", "content": with_rules(RULES, "When does boat 2 leave?")}]


def test_a_chat_holds_the_rules_once_and_the_earlier_answers():
    chat = messages(RULES[:2], ["Boat 1?", "And boat 2?"], ["At 31 past."])
    assert [m["role"] for m in chat] == ["system", "user", "assistant", "user"]
    assert chat[1]["content"] == with_rules(RULES[:2], "Boat 1?") and chat[2]["content"] == "At 31 past." and chat[3]["content"] == "And boat 2?"


def test_without_the_earlier_answers_it_is_one_question():
    for said in ((), [""], ["a", "b"]):
        chat = messages(RULES[:2], ["Boat 1?", "And boat 2?"], said)
        assert len(chat) == 2 and chat[1]["content"].endswith("QUESTION: Boat 1? And boat 2?")


def test_the_same_settings_as_in_the_test():
    reader, sent = play(reply(" At 31 past. "))
    assert reader(RULES, ["Boat 1?"]) == "At 31 past." and reader.trouble == ""
    body = sent[0][0]
    assert body["temperature"] == 0 and body["max_tokens"] == LONGEST and not body["cache_prompt"] and body["chat_template_kwargs"] == {"enable_thinking": False}
    assert reader.last["read"] == 5 and reader.last["write_s"] == 0.2


def test_too_long_leaves_out_the_last_rules_only():
    reader, sent = play(TooLong(), TooLong(), reply("At 31 past."))
    assert reader(RULES, ["Boat 1?"]) == "At 31 past." and reader.last["rules"] == 6
    assert sent[-1][0]["messages"][1]["content"] == with_rules(RULES[:6], "Boat 1?")
    reader, _ = play(*[TooLong()] * 8)
    assert reader(RULES, ["Boat 1?"]) == "" and reader.trouble


def test_any_trouble_shows_the_rules_alone():
    for bad in (TimeoutError(), ConnectionRefusedError(), {"error": "x"}, {"choices": []}, reply(None), reply("At 31", "length")):
        reader, _ = play(bad)
        got = steps.answer(["Boat 1?"], lambda turns: RULES, reader)
        assert got["explanation"] == "" and got["note"] == steps.NO_READER and len(got["cards"]) == 8 and reader.trouble


def test_the_time_left_gets_shorter():
    reader, sent = play(TooLong(), reply("x"))
    reader(RULES, ["Boat 1?"])
    assert sent[1][1] <= sent[0][1] <= reader.seconds


def test_through_the_fixed_steps():
    reader, sent = play(reply(f"At 32 past.\n\nSource: {name(RULES[1])}."))
    got = steps.answer(["Boat 1?", "And boat 2?"], lambda turns: RULES, reader, ["At 31 past."])
    assert got["explanation"].startswith("At 32") and len(sent[0][0]["messages"]) == 4


def test_the_engine_listens_here_only_and_keeps_nothing(monkeypatch, tmp_path):
    import reader as r
    seen = {}

    class Fake:
        def __init__(self, line, **kw):
            seen.update(line=line, **kw)

        def poll(self):
            return 0
    monkeypatch.setattr(r.subprocess, "Popen", Fake)
    monkeypatch.setattr(r.urllib.request, "urlopen", lambda *a, **k: None)
    (tmp_path / "m").write_text("")
    Reader(tmp_path / "m", tmp_path / "m")
    line = seen["line"]
    assert line[line.index("--host") + 1] == "127.0.0.1" and line[line.index("--cache-ram") + 1] == "0"
    assert {"--no-slots", "--no-ui", "--offline", "--log-disable"} <= set(line) and seen["stdout"] == seen["stderr"] == r.subprocess.DEVNULL


def test_the_sample_runs_from_the_shortest_to_the_longest():
    rows = [{"prompt_tokens": n} for n in (5, 1, 4, 2, 3)]
    assert [r["prompt_tokens"] for r in spread(rows, 3)] == [1, 3, 5] and len(spread(rows, 99)) == 5
