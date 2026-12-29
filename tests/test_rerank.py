"""The second step after the search, on invented rules."""
import numpy as np

from rerank import choose, first_few, first_found, new_order
from search import Search

RULES = [{"id": "k:1", "text": "kites fly"}, {"id": "k:2", "text": "camels walk"}, {"id": "k:3", "text": "boats float"}]


def test_each_question_is_searched_by_the_model_that_left_out_its_part():
    questions = [{"text": "zzz", "part": 1}, {"text": "zzz", "part": 0}, {"text": "zzz", "part": 1}]
    eye = np.eye(3)
    vectors = {"rules_0": eye, "rules_1": eye[::-1], "questions_0": eye[[0]], "questions_1": eye[[0, 1]]}
    assert [f[0] for f in first_found(RULES, questions, vectors)] == ["k:3", "k:1", "k:2"]
    assert len(first_found(RULES, questions, vectors, n=2)[0]) == 2


def test_the_new_order_alone_or_with_the_search():
    found = ["a", "b", "c"]
    assert new_order(found, [0.1, 0.2, 0.9], "alone") == ["c", "b", "a"]
    assert new_order(found, [0.5, 0.5, 0.5], "alone") == found
    assert new_order(found, [0.9, 0.1, 0.5], "with search") == ["a", "b", "c"]
    assert new_order(["a", "b"], [0.1, 0.9, -np.inf], "alone") == ["b", "a"]      # fewer rules found than there are places


def test_only_the_first_few_are_read_again():
    found, scores = ["a", "b", "c", "d"], [0.1, 0.9, 0.2, 5.0]
    assert first_few(found, scores, 2, "alone") == ["b", "a", "c", "d"]
    assert first_few(found, scores, 4, "alone") == ["d", "b", "c", "a"]
    assert first_few(found, scores, 50) == new_order(found, scores, "with search")


def test_the_simplest_close_setting_is_chosen_and_only_if_it_is_worth_it():
    small, trained, large = ("ettin-32m", "as it is", "alone"), ("ettin-32m", "trained", "with search"), ("ettin-150m", "trained", "alone")
    assert choose({small: .85, trained: .912, large: .92}, before=.86) == trained
    assert choose({small: .85, trained: .90, large: .92}, before=.86) == large
    assert choose({small: .86, trained: .87, large: .88}, before=.86) is None
    assert choose({small: .884, trained: .891, large: .893}, before=.86) == trained      # the simplest is close to the best but adds too little


def test_the_search_uses_the_second_reading_only_when_it_has_one():
    rules = [{"id": i, "kind": "clause", "off_page": False, "text": t} for i, t in (("k:1", "kite rope"), ("k:2", "kite sail"), ("k:3", "kite deck"))]
    embed, asked = lambda texts: np.tile([1.0, 0.0], (len(texts), 1)), []

    def second(question, texts):
        asked.append((question, [t.strip() for t in texts]))
        return [float("deck" in t) * 9 for t in texts]
    ids = lambda **kw: [c["id"] for c in Search(rules, embed, **kw).find(["kite"], n=3)]
    assert ids() == ["k:1", "k:2", "k:3"]
    assert ids(second=second)[0] == "k:1" and set(ids(second=second)[:2]) == {"k:1", "k:3"}      # 1st and 2nd against 3rd and 1st
    assert asked[0] == ("kite", ["kite rope", "kite sail", "kite deck"])
    assert [c["id"] for c in Search(rules, embed, second=second).find(["kite"], how="words")] == ["k:1", "k:2", "k:3"]


def test_the_search_sends_only_the_first_few_to_the_second_reading(monkeypatch):
    monkeypatch.setattr("search.READ_AGAIN", 2)
    rules = [{"id": i, "kind": "clause", "off_page": False, "text": t} for i, t in (("k:1", "kite rope"), ("k:2", "kite sail"), ("k:3", "kite deck"))]
    seen = []
    second = lambda question, texts: seen.append(len(texts)) or [0.0, 1.0]
    found = Search(rules, lambda texts: np.tile([1.0, 0.0], (len(texts), 1)), second=second).find(["kite"], n=3)
    assert seen == [2] and found[2]["id"] == "k:3"
