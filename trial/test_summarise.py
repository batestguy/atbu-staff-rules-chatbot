"""Checks that the pass/fail limits catch each kind of failure."""
import json

import pytest
import summarise


def make_run(tmp_path, first_ms=5000, speed=8.0, hwm=1_500_000, skip=0):
    folder = tmp_path / "2B"
    folder.mkdir()
    mem = "" if hwm is None else f"VmHWM_kB={hwm}\n"
    (folder / "run.txt").write_text(f"file_bytes=1280835840\nready=yes\n{mem}")
    for q in summarise.QUESTIONS[skip:]:
        (folder / f"{q}.json").write_text(json.dumps({
            "timings": {"prompt_ms": first_ms, "predicted_per_second": speed},
            "choices": [{"message": {"content": "ok"}}]}))
    return summarise.summarise_model(folder, {"MemTotal_kB": "4000000"})


def test_good_run_passes(tmp_path):
    assert make_run(tmp_path)["problems"] == []


@pytest.mark.parametrize("change,problem", [
    ({"first_ms": 15001}, "first word too slow"),
    ({"speed": 4.9}, "writes too slowly"),
    ({"hwm": 2_000_001}, "uses over half the memory"),
    ({"hwm": None}, "memory not measured"),
    ({"skip": 1}, "did not answer every question"),
    ({"skip": 4}, "did not answer every question"),
])
def test_each_failure_is_caught(tmp_path, change, problem):
    assert problem in make_run(tmp_path, **change)["problems"]
