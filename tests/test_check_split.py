"""The check of split clauses against the page, with planted mistakes. The rules here are invented."""
from check_split import build, mark

SHOWN = [{"id": f"x:{n}", "section": f"{n}.1", "kind": "clause", "lead_in": f"{n}. Bells of kind {n}, of which:", "page_start": n, "page_end": n,
          "text": f"{n}.1 Crews shall ring {n + 30} bells before noon.\nThey rest.\nThey eat.\nThey sail."} for n in range(1, 61)]


def test_a_careful_checker_passes_and_its_marks_count_for_the_true_record():
    items, key = build(SHOWN)
    planted = {k: v for k, v in key.items() if "planted" in v}
    assert len(items) == 60 and len(planted) == 20 and {v["planted"] for v in planted.values()} == {"text", "missing", "merged", "lead_in", "label", "page"}
    for item, record in zip(items, SHOWN):
        same = (item["label"], item["pdf_pages"][0], item["text"], item["lead_in"]) == (record["section"], record["page_start"], record["text"], record["lead_in"])
        assert same != (item["number"] in planted)
    careful = {k: {"what": {"missing": "text", "merged": "other"}.get(v["planted"], v["planted"]), "printed": v["printed"]} for k, v in planted.items()}
    caught, all_planted, passed, real = mark(key, careful)
    assert len(caught) == len(all_planted) == 20 and len(passed) == 40 and real == {}


def test_a_lazy_checker_catches_nothing_and_a_real_problem_is_not_passed():
    _, key = build(SHOWN)
    assert mark(key, {})[0] == []
    clean = next(k for k, v in key.items() if "planted" not in v)
    _, _, passed, real = mark(key, {clean: {"what": "text", "printed": "bell"}})
    assert key[clean]["fingerprint"] not in passed and real[clean]["id"] == key[clean]["id"]


def test_mistakes_are_planted_in_clauses_that_already_passed():
    shown = [{**r, "checked_by_ai": n < 40} for n, r in enumerate(SHOWN)]
    _, key = build(shown)
    assert all(int(k) <= 40 for k, v in key.items() if "planted" in v) and sum("planted" in v for v in key.values()) == 20
