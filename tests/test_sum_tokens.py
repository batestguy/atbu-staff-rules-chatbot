"""Hiding the results of sums from learning, and stopping and going on, on invented rules. Each letter is a token here."""
import json
import re

from check_questions import ROOT
from rehearse_sums import MADE, NONE, SUMS, conversation, judged, passes
from sum_tokens import END, as_staff_saw_it, at_a_sum, encode, ids_of, pieces, sources, with_engine, write
from sums import SUM

TEXT = "Four weeks from 5 May is {5 May + 4 weeks = 2 June}, and 1 June is {1 June vs 2 June = earlier than} that, so yes."
GIVEN = "I came on 5 May. Can I stay until 1 June? A boat may stay for 4 weeks."
ids = lambda text: [ord(c) for c in text]
text_of = lambda some: "".join(map(chr, some))


def test_only_the_results_are_hidden():
    assert "".join(p for p, _ in pieces(TEXT)) == TEXT and [p for p, learned in pieces(TEXT) if not learned] == [" 2 June}", " earlier than}"]
    one = encode([1, 2], TEXT, ids)
    assert text_of(one["input_ids"][2:]) == TEXT + END and one["labels"][:2] == [-100, -100] and len(one["labels"]) == len(one["input_ids"]) == len(one["attention_mask"])
    assert text_of(t for t in one["labels"] if t != -100) == "Four weeks from 5 May is {5 May + 4 weeks =, and 1 June is {1 June vs 2 June = that, so yes." + END
    plain = encode([1], "No sum here.", ids)
    assert plain["labels"][1:] == plain["input_ids"][1:] == ids("No sum here." + END)
    assert encode([], "{1 + 1 = 2}", ids)["labels"][-len(END):] == ids(END)      # the end is learned even right behind a sum


def reader(script, seen=None):
    """A Reader that has learned the script by heart, makes up results if nobody stops it, and stops at the end of a sum."""
    def go_on(so_far):
        if seen is not None:
            seen.append(ids_of(so_far, ids))
        rest = script[len(so_far):]
        return next((rest[:n] for n in range(1, len(rest)) if at_a_sum(rest[:n])), rest)
    return go_on


def test_reader_stops_code_adds_the_result_and_reader_goes_on():
    seen = []
    assert write(reader(TEXT, seen), GIVEN) == {"got": "Four weeks from 5 May is 2 June, and 1 June is earlier than that, so yes.", "raw": TEXT}
    trained = ids_of(TEXT, ids)
    assert len(seen) == 3 and all(s == trained[:len(s)] for s in seen)      # it goes on from the very tokens it learned from


def test_a_sum_that_cannot_be_done_hides_the_answer():
    for bad in ("It is {5 May + 9 weeks = 7 July}.", "It is {5 May plus 4 weeks = 2 June}."):
        got = write(reader(bad), GIVEN)
        assert got["got"] == "" and got["refused"] and got["raw"].endswith("=")
    assert write(reader("It is {5 May + 4 weeks"), GIVEN)["refused"]


def test_an_engine_that_stops_at_every_equals_sign():
    script = "I write a = b. " + TEXT
    def ask(tokens):
        rest = script[len(text_of(tokens[1:])):]
        return (rest.split("=")[0], True) if "=" in rest else (rest, False)
    assert write(with_engine(ask, [7], ids), GIVEN)["raw"] == script
    assert len(with_engine(lambda tokens: ("x", True), [7], ids)("")) == 16      # one that never ends is given up


def test_earlier_answers_stand_as_on_the_screen():
    chat = [{"role": "user", "content": "a"}, {"role": "assistant", "content": TEXT}, {"role": "user", "content": "b"}]
    seen = as_staff_saw_it(chat)
    assert seen[1]["content"].startswith("Four weeks from 5 May is 2 June, and") and seen[::2] == chat[::2] and chat[1]["content"] == TEXT and sources(chat) == "a b"


def test_the_rehearsal_has_20_sums_and_4_without_and_its_limits_bite():
    first, other = ([conversation(r, q, a, v[n]) for r, q, a, *v in MADE] for n in (0, 1))
    has = [bool(SUM.search(c["messages"][-1]["content"])) for c in first]
    assert has == [True] * SUMS + [False] * NONE and all(a != b for a, b in zip(first, other))
    good = [write(reader(c["messages"][-1]["content"]), sources(c["messages"])) for c in first + other]
    full, _ = judged(good, first + other)
    assert passes(full, full)
    for n, spoiled in ((0, {"got": "", "raw": "A permit lasts {4 weeks =", "refused": "x"}), (0, {"got": "I do not know.", "raw": "I do not know."}), (21, {**good[0]})):
        bad, _ = judged([spoiled if i == n else a for i, a in enumerate(good)], first + other)
        assert not passes(bad, full) and not passes(full, bad)


def test_the_notebook_uses_these_files_and_the_engine_of_the_trials():
    cells = ["".join(c["source"]) for c in json.loads((ROOT / "notebooks" / "train.ipynb").read_text(encoding="utf-8"))["cells"]]
    proven = (ROOT / "notebooks" / "prove_setup.ipynb").read_text(encoding="utf-8")
    assert re.search(r"b13368", cells[-1]) and re.search(r"[0-9a-f]{64}", cells[-1])[0] in proven
    assert all(f"sum_tokens.{f}(" in "\n".join(cells) for f in ("encode", "write", "with_engine", "as_staff_saw_it", "ids_of", "sources", "at_a_sum"))
