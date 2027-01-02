"""The compact (Q4_K_M) version of a finished Reader: made on Colab, compared with the full one on the practice questions. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\compact.py prepare compact-2B-3408 reader9-2B-3408-epochs1
    then, in WSL:  notebooks/run_alone_on_colab.sh compact compact-2B-3408
    .venv\\Scripts\\python.exe src\\compact.py join compact-2B-3408 atbu-reader-1      the parts to one file, models/atbu-reader-1-Q4_K_M.gguf, checked by checksum
    .venv\\Scripts\\python.exe src\\compact.py score compact-2B-3408                  the limits of docs/PLAN.md (2027-01-02, "The compact version")

All 245 questions go to the compact version on the graphics card, because that takes minutes. Staff use it on an ordinary processor, which can give
other answers from the same file, so every fifth question is asked there too and the two are compared.
"""
import hashlib
import json
import re
import shutil
import sys

from check_questions import ROOT
from judge_questions import read, write
from score_practice import cut_off, even_marks, kind, numbers, split

CONTROL, EVERY = 12, 5      # one practice question in 12 is asked of the full model again; one in 5 of the compact one on the processor


def limits(full, small, slow, asked):
    """[(what, got, "at least" or "at most", limit)]. full, small: answers to all practice questions; slow: {row number: the processor's answer}. Fixed before the file was made."""
    was, now = ({k: sum(v.values()) for k, v in even_marks(rows, asked).items()} for rows in (full, small))
    return [("points to the right rule", now["points to the right rule"], "at least", 168),
            ("points to the right rule, against the full one", now["points to the right rule"], "at least", was["points to the right rule"] - 6),
            ("declines when it should", now["declines when it should"], "at least", 28),
            ("declines when it should not", now["declines when it should not"], "at most", 8),
            ("has a number the rules lack", now["has a number the rules lack"], "at most", 8),
            ("gives every number, against the full one", now["gives every number"], "at least", was["gives every number"] - 4),
            ("cut off before its end", now["cut off before its end"], "at most", 2),
            ("the processor names the same rules, or declines too", sum(same_outcome(small[i]["got"], a) for i, a in slow.items()), "at least", len(slow) - 3)]


def same_outcome(a, b):
    return kind(a) == kind(b) and split(a)[1] == split(b)[1]


def keeps(rows):
    return all(got >= n if way == "at least" else got <= n for _, got, way, n in rows)


def joined(parts, target, whole):
    """Put the parts together in order and keep the file only if its checksum is right."""
    digest, new = hashlib.sha256(), target.with_name(target.name + ".new")
    with open(new, "wb") as f:
        for p in parts:
            raw = p.read_bytes()
            digest.update(raw)
            f.write(raw)
    if digest.hexdigest() != whole:
        new.unlink()
        raise ValueError("the joined file is not the one that was made")
    new.replace(target)


def prepare(run, model):
    out, source = ROOT / "runs" / run, ROOT / "runs" / model
    if (out / "config.json").exists():
        sys.exit(f"{out} already exists. Runs are never overwritten.")
    out.mkdir(parents=True, exist_ok=True)
    was = read(source / "config.json", None)
    for name in ("practice.jsonl", "adapter.tar"):
        shutil.copyfile(source / name, out / name)
    sums = {name: hashlib.sha256((out / name).read_bytes()).hexdigest() for name in ("practice.jsonl", "adapter.tar")}
    assert sums["practice.jsonl"] == was["data_sha256"]["practice.jsonl"], "these are not the practice questions of that run"
    write(out / "config.json", {"run": run, "reader": model, **{k: was[k] for k in ("model", "revision", "seed", "rank", "max_tokens")},
                                "control_every": CONTROL, "processor_every": EVERY, "data_sha256": sums})
    write(out / "before.json", [r["got"] for r in read(source / "practice_answers.json", None)][::CONTROL])
    print("ready:", out)


def join(run, name):
    out, target = ROOT / "runs" / run, ROOT / "models" / f"{name}-Q4_K_M.gguf"
    if target.exists():
        sys.exit(f"{target} already exists.")
    made = read(out / "made.json", None)
    joined([out / p for p in made["parts"]], target, made["sha256"])
    print(f"{target}: {target.stat().st_size:,} bytes, checksum right")


def rules_of(text, by_name):
    """The clauses shown in a prompt, found again by the names in square brackets."""
    return [by_name[n] for n in re.findall(r"^\[(.+?)\]$", text, re.M) if n in by_name]


def shown(rows, chats, by_name):
    """What staff would see of each answer: whole, shortened or hidden, or a decline."""
    from steps import COMPARE, NOT_COVERED, check
    out = []
    for chat, r in zip(chats, rows, strict=True):
        said = [m["content"] for m in chat[:-1] if m["role"] == "user"]
        got = check(r["got"], rules_of(said[0], by_name), [s.split("QUESTION:")[-1].strip() for s in said])
        out.append("declined" if got["note"] == NOT_COVERED else "hidden" if not got["explanation"] else "shortened" if COMPARE in got["note"] else "whole")
    return out


def score(run):
    from collections import Counter

    from number_sets import every_clause
    from prompts import name
    out = ROOT / "runs" / run
    config, chats = read(out / "config.json", None), [json.loads(x)["messages"] for x in (out / "practice.jsonl").read_text(encoding="utf-8").splitlines()]
    full, small = read(ROOT / "runs" / config["reader"] / "practice_answers.json", None), read(out / "compact_gpu.json", None)
    slow = {r["row"]: r["got"] for r in read(out / "compact_cpu.json", None)}
    if not len(chats) == len(full) == len(small) or any(a["wanted"] != b["wanted"] for a, b in zip(full, small)) or sorted(slow) != list(range(len(chats)))[::config["processor_every"]]:
        sys.exit("These are not answers to the same questions.")
    asked = ["\n".join(m["content"] for m in c[1:-1]) for c in chats]
    print("made:", {k: v for k, v in read(out / "made.json", None).items() if k != "parts"})
    was, now = even_marks(full, asked), even_marks(small, asked)
    print("\nFull and compact, all practice questions")
    for what in was:
        a, b = was[what], now[what]
        print(f"  {what}: {sum(a.values())} and {sum(b.values())} of {len(a)} (only full {sum(a[i] and not b[i] for i in a)}, only compact {sum(b[i] and not a[i] for i in a)})")
    print(f"  word for word the same: {sum(a['got'] == b['got'] for a, b in zip(full, small))}; the same rules or decline: {sum(same_outcome(a['got'], b['got']) for a, b in zip(full, small))}; "
          f"the same numbers: {sum(numbers(a['got']) == numbers(b['got']) for a, b in zip(full, small))}")
    by_name = {}
    for c in every_clause().values():
        by_name.setdefault(name(c), c)
    print("  what staff would see, full:", dict(Counter(shown(full, chats, by_name))), "\n  what staff would see, compact:", dict(Counter(shown(small, chats, by_name))))
    print(f"\nProcessor against graphics card, {len(slow)} questions: {sum(small[i]['got'] == a for i, a in slow.items())} word for word the same")
    rows = limits(full, small, slow, asked)
    print("\nLimits")
    for what, got, way, n in rows:
        print(f"  {what}: {got}, {way} {n}: {'kept' if keeps([(what, got, way, n)]) else 'NOT KEPT'}")
    print("\nTHE COMPACT VERSION IS KEPT" if keeps(rows) else "\nTHE COMPACT VERSION IS NOT KEPT")


if __name__ == "__main__":
    steps = {"prepare": prepare, "join": join, "score": score}
    if len(sys.argv) < 3 or sys.argv[1] not in steps or len(sys.argv) != (3 if sys.argv[1] == "score" else 4):
        sys.exit(__doc__)
    steps[sys.argv[1]](*sys.argv[2:])
