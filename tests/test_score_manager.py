"""Counting for the manager, on invented rules."""
from score_manager import report, split


def test_sets_never_share_a_rule_or_a_close_relative():
    needed = [[f"r{n % 40}"] for n in range(200)] + [["r1", "r2"], ["r3", "r4"]]
    sets = split(needed, [("r5", "r6"), ("r6", "r7")], {"work": 20, "gate": 100})
    assert [len(v) for v in sets.values()] == [20, 100]
    rules = [{i for n in v for i in needed[n]} for v in sets.values()]
    assert not rules[0] & rules[1]
    for family in ({"r1", "r2"}, {"r3", "r4"}, {"r5", "r6", "r7"}):
        assert sum(bool(family & r) for r in rules) <= 1
    assert sets == split(needed, [("r5", "r6"), ("r6", "r7")], {"work": 20, "gate": 100})


def test_the_report_counts_wins_losses_and_trouble():
    row = lambda needed, mine, fixed, **kw: {"needed": needed, "manager": mine, "fixed": fixed, "picked": mine[:1], "asked": [], "ask": False, "trouble": "", "use": [], **kw}
    got = report([row(["a"], ["a"], ["b"]), row(["a", "b"], ["a", "b"], ["a", "b"]), row(["c"], ["d"], ["c"], trouble="too slow", picked=[]), row(["d"], ["d"], ["e"], asked=["x"])])
    assert (got["manager"], got["fixed steps"], got["won"], got["lost"], got["passes"]) == (3, 2, 2, 1, True)
    assert got["every needed rule among its own picks"] == 2 and got["fell back"] == {"too slow": 1} and got["searched again"] == 1 and got["picked nothing"] == 0
