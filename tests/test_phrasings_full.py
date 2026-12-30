"""The full run for the everyday phrasings, on invented rules and made-up vectors. No model is loaded."""
import json

import numpy as np

from check_questions import ROOT
from phrasings import best_of, order
from phrasings_full import HOW, agree, choose, final_orders, interval, nearly_the_same
from search import DEPTH, READ_AGAIN, RRF, WEIGHTS


def in_the_notebook():
    """The part of the notebook that puts rules in order, run here so that it cannot drift away from src/search.py."""
    cells = json.loads((ROOT / "notebooks" / "phrasings.ipynb").read_text(encoding="utf-8"))["cells"]
    space = {"CONFIG": {"depth": DEPTH, "weights": WEIGHTS, "rrf": RRF}}
    exec(next(t for t in ("".join(c["source"]) for c in cells) if "def four_orders" in t), space)
    return space["four_orders"]


def made_up(folder):
    rng, four_orders = np.random.default_rng(1), in_the_notebook()
    unit = lambda n: (lambda v: (v / np.linalg.norm(v, axis=1, keepdims=True)).astype(np.float16))(rng.normal(size=(n, 8)))
    rules = [{"id": f"k:{n}", "phrasings": ["x"] * (n % 3)} for n in range(70)]
    owner, rows = np.array([n for n, r in enumerate(rules) for _ in r["phrasings"]]), []
    for k in range(5):
        own, more, asked, found = unit(70), unit(len(owner)), unit(4), []
        for n, v in enumerate(asked.astype(np.float32)):
            q = {"part": k, "needed": [n], "plain": rng.permutation(70)[:rng.integers(0, 50)].tolist(), "joined": rng.permutation(70)[:50].tolist()}
            rows.append(q)
            near = own.astype(np.float32) @ v
            found.append(four_orders(q, near, best_of(near, more.astype(np.float32) @ v, owner)))
        np.savez(folder / f"round-search-{k}.npz", rules=own, questions=asked, found=np.array(found, dtype=np.int16), **({"phrasings": more} if k == 0 else {}))
        read = [(4 * k + n, i) for n, four in enumerate(found) for i in {i for some in four for i in some[:READ_AGAIN]}]
        np.savez(folder / f"round-rerank-{k}.npz", question=[n for n, _ in read], rule=[i for _, i in read], score=[-float(i) for _, i in read])
    return rules, rows


def test_the_notebook_puts_rules_in_the_same_order_as_the_search(tmp_path):
    rules, rows = made_up(tmp_path)
    assert agree(rules, rows, tmp_path) == 1
    near = np.array([.1, .3, .2])
    assert [i for i in in_the_notebook()({"plain": [2], "joined": []}, near, near)[1] if i >= 0] == order([], near) == [1, 2, 0]


def test_only_the_first_rules_are_read_again(tmp_path):
    _, rows = made_up(tmp_path)
    orders = final_orders(rows, tmp_path)
    found = np.load(tmp_path / "round-search-2.npz")["found"]
    for s, setting in enumerate(HOW):
        got = found[1][s].tolist()
        assert sorted(orders[setting][9][:READ_AGAIN]) == sorted(got[:READ_AGAIN]) and orders[setting][9][READ_AGAIN:] == got[READ_AGAIN:]


def test_the_rule_for_choosing():
    assert choose({"words": (.020, .01), "meaning": (.024, .01), "both": (.025, .01)}) == "words"
    assert choose({"words": (.019, .01), "meaning": (.024, .01), "both": (.025, .01)}) == "meaning"
    assert choose({"words": (.020, .01), "meaning": (.024, -.001), "both": (.009, .001)}) == "words"
    assert choose({"words": (.02, 0), "meaning": (.009, .001), "both": (0, 0)}) is None


def test_the_interval_follows_the_rules_and_not_the_single_questions():
    better, worse = np.array([True] * 40 + [False] * 40), np.array([False] * 80)
    alone, together = interval(better, worse, range(80)), interval(better, worse, [n // 10 for n in range(80)])
    assert alone[0] < .5 < alone[1] and together[1] - together[0] > 2 * (alone[1] - alone[0])


def test_a_question_that_is_nearly_a_phrasing():
    assert nearly_the_same("Can I feed the gulls?", ["May I feed gulls"]) is False      # 'may' is a word that counts
    assert nearly_the_same("Can I feed the gulls?", ["Do you feed the gulls"]) is True
    assert nearly_the_same("Can I feed the gulls?", ["Who may feed gulls at the ferry"]) is False
