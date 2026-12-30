"""The search, on invented rules. No model is loaded: a small stand-in plays the meaning search."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from score_search import shares, why
from search import ASK, Embedder, Search, WordSearch, cached_vectors, merge, query, ready, terms

BASE = {"chapter_title": "", "section_title": "", "lead_in": "", "kind": "clause", "off_page": False}
RULES = [{**BASE, "id": "s:1", "text": "Ferry crews may take six hours to read."},
         {**BASE, "id": "s:2", "section_title": "Umbrella allowance", "text": "The sum is N50 a year."},
         {**BASE, "id": "s:3", "text": "Bells ring at noon in the harbour."},
         {**BASE, "id": "s:4", "kind": "heading", "text": "Umbrella"},
         {**BASE, "id": "s:5", "off_page": True, "text": "Umbrella umbrella."},
         {**BASE, "id": "s:6", "doubtful": True, "text": "Umbrella umbrella."}]
TOPICS = ({"umbrella", "parasol", "n50"}, {"bells", "noon", "midday"}, {"ferry", "read", "books"})


def embed(texts):
    found = np.array([[sum(w.strip("?.").lower() in t for w in x.split()) + 0.01 for t in TOPICS] for x in texts], dtype=np.float32)
    return found / np.linalg.norm(found, axis=1, keepdims=True)


embed.label = "stand-in"


def ids(found):
    return [c["id"] for c in found]


def test_a_rule_is_found_by_its_title_and_by_a_different_ending_of_a_word():
    assert ids(Search(RULES).find(["umbrellas allowances"])) == ["s:2"]
    for one, other in (("day fee leave duty allowance", "days fees leaves duties allowances"), ("reading marked", "read mark")):
        assert terms(one) == terms(other)
    assert terms("class status basis") == ["class", "status", "basis"]


def test_a_rule_is_found_by_the_words_it_depends_on():
    rules = RULES + [{**BASE, "id": "s:7", "lead_in": "The following are not allowed on deck:", "text": "(a) kites"}]
    assert ids(Search(rules).find(["What is not allowed on deck?"]))[0] == "s:7"


def test_headings_cut_off_rules_and_doubtful_rules_are_never_shown():
    shown = ids(Search(RULES, embed).find(["umbrella"], n=10))
    assert shown[0] == "s:2" and not {"s:4", "s:5", "s:6"} & set(shown)


def test_meaning_finds_what_words_miss():
    assert Search(RULES).find(["parasol"]) == []
    assert ids(Search(RULES, embed).find(["parasol"]))[0] == "s:2"


def test_a_follow_up_is_searched_with_what_was_said_before():
    turns = ["What is the umbrella sum?", "And for juniors?"]
    assert ids(Search(RULES).find(turns))[0] == "s:2" and Search(RULES).find(turns[-1:]) == []
    assert query(turns) == "What is the umbrella sum? And for juniors?"


def test_the_search_counts_meaning_for_more_only_when_told():
    vectors = {"sail": [1, 0], "kite sail rope": [0, 1]}
    embed = lambda texts: np.array([vectors.get(t.replace(ASK, ""), [0.0, 0.0]) for t in texts], dtype=float)
    rules = [{**RULES[0], "id": f"w:{n}", "chapter_title": "", "section_title": "", "lead_in": "", "text": t} for n, t in enumerate(["kite", "sail"])]
    asked = np.array([1.0, 0.0])
    order = lambda **kw: Search(rules, embed, lambda t, e: np.array([[0.0, 1.0], [1.0, 0.0]]), **kw).ranked("kite", asked=asked)
    assert order() == order(weights=(3, 1)) == [0, 1] and order(weights=(1, 99)) == [1, 0]
    assert Search(rules, embed, weights=(1, 99)).ranked("kite", "words") == [0]


@pytest.mark.parametrize("lists, wanted", [
    (([1, 2, 3], [2, 4]), [2, 1, 4, 3]),        # in both lists beats first in one
    (([1, 2], [2, 1]), [1, 2]),                 # a tie keeps the order of the first list
    (([], [7]), [7]),
])
def test_merging_by_rank(lists, wanted):
    assert merge(*lists) == wanted


def test_a_list_can_count_for_more_and_equal_weights_change_nothing():
    lists = ([1, 2, 3], [3, 4, 2])
    assert merge(*lists, weights=(1, 1)) == merge(*lists)
    assert merge([1, 2], [2, 1]) == [1, 2] and merge([1, 2], [2, 1], weights=(1, 2)) == [2, 1]
    assert merge([1], [2], weights=(1, 3)) == [2, 1]
    with pytest.raises(ValueError):
        merge(*lists, weights=(1,))


def test_a_rare_word_counts_for_more_than_a_common_one():
    found = WordSearch(["staff staff staff staff", "kite crew", "staff pay", "staff house", "staff boat"]).ranked("staff kite")
    assert found[0] == 1


def test_a_short_rule_beats_a_long_one_with_the_same_word():
    assert WordSearch(["kite " + "rope sail mast deck " * 9, "kite rope"]).ranked("kite") == [1, 0]


def test_the_meaning_search_is_asked_with_the_words_its_model_expects_and_rules_are_not():
    seen = []

    def spy(texts):
        seen.append(list(texts))
        return embed(texts)
    Search(RULES, spy).find(["parasol"])
    assert seen[1] == [ASK + "parasol"] and not any(t.startswith(ASK) for t in seen[0])


def test_the_first_position_is_used_and_scaled_to_length_one():
    class Coded:
        ids = attention_mask = type_ids = [1, 2]
    e = Embedder.__new__(Embedder)
    e.inputs = {"input_ids"}
    e.tokenizer = type("T", (), {"encode_batch": lambda self, some: [Coded() for _ in some]})()
    e.model = type("M", (), {"run": lambda self, _, feed: [np.array([[[3.0, 4.0], [100.0, 0.0]]] * len(feed["input_ids"]))]})()
    assert np.allclose(e(["a", "b"]), [[0.6, 0.8]] * 2)


def test_vectors_are_kept_until_a_word_changes(tmp_path):
    calls = []

    def count(texts):
        calls.append(len(texts))
        return embed(texts)
    count.label = "one model"
    for texts in (["a umbrella"], ["a umbrella"], ["a parasol"]):
        cached_vectors(texts, count, tmp_path)
    assert calls == [1, 1]
    count.label = "another model"
    cached_vectors(["a parasol"], count, tmp_path)
    assert calls == [1, 1, 1]


def test_a_question_that_needs_two_rules_counts_only_when_both_are_shown():
    records = [{"kind": "fact", "questions": ["a"], "clauses": ["x"]}, {"kind": "compare", "questions": ["b"], "clauses": ["x", "y"]}]
    scores, missed = shares(records, lambda r: ["x", "z", "z", "z", "z", "y"])
    assert scores["all"][1] == 0.5 and scores["compare"][5] == 0 and scores["compare"][8] == 1
    assert [m["questions"] for m in missed] == [["b"]]


def test_misses_are_sorted_by_what_was_shown_instead():
    def rule(i, book, chapter, text):
        return {**BASE, "id": i, "doc_id": book, "staff_group": book, "chapter": chapter, "text": text}
    rules = [rule("s:1", "senior", "1", "kites fly at noon"), rule("j:1", "junior", "1", "kites fly at noon daily"),
             rule("s:2", "senior", "1", "ropes are red"), rule("s:3", "senior", "9", "boats leak")]
    missed = [{"needed": ["s:1"], "found": [i]} for i in ("j:1", "s:2", "s:3")]
    assert why(missed, rules) == {"the near copy from the other book": 1, "another rule from the right chapter": 1, "something else": 1}


def test_vectors_are_kept_in_parts_so_one_change_does_not_redo_them_all(tmp_path):
    calls = []

    def count(texts):
        calls.append(list(texts))
        return embed(texts)
    count.label = "one model"
    first = cached_vectors(["a umbrella", "b", "c parasol"], count, tmp_path, part=2)
    again = cached_vectors(["a umbrella", "b", "d kite"], count, tmp_path, part=2)
    assert calls == [["a umbrella", "b"], ["c parasol"], ["d kite"]] and (first[:2] == again[:2]).all() and len(again) == 3


def test_a_new_rule_that_was_not_compared_with_its_page_is_left_out():
    assert ready({"checked_by_ai": True}) and ready({"id": "a staff rule"}) and not ready({"checked_by_ai": False})


def test_phrasings_are_for_word_search_only():
    seen, given = [], {"s:1": ["May the crew bring novels?"], "s:2": [], "s:3": ["When is the parasol lunch?"]}
    second = lambda question, texts: seen.extend(texts) or [0.0] * len(texts)
    plain, more = Search(RULES, embed), Search(RULES, embed, second=second, phrasings=lambda rules: [given[r["id"]] for r in rules])
    assert ids(Search(RULES).find(["novels"])) == [] and ids(more.find(["novels"], how="words")) == ["s:1"]
    assert np.array_equal(plain.vectors, more.vectors)
    more.find(["novels"])
    assert seen and not any("novels" in t for t in seen)
