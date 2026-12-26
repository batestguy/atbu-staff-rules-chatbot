"""Turn trial results into one table and a pass/fail against the limits in trial/README.md.

Usage: python trial/summarise.py trial/results/<run> [...]
"""
import json
import statistics
import sys
from pathlib import Path

QUESTIONS = sorted(p.stem for p in (Path(__file__).parent / "requests").glob("*.json"))
MAX_FIRST_WORD_S = 15.0
MIN_TOKENS_PER_S = 5.0
MAX_MEMORY_SHARE = 0.5


def read_kv(path):
    if not path.exists():
        return {}
    return dict(l.split("=", 1) for l in path.read_text(encoding="utf-8").splitlines() if "=" in l)


def summarise_model(folder, device):
    run = read_kv(folder / "run.txt")
    timings, answers = [], {}
    for q in QUESTIONS:
        path = folder / f"{q}.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            timings.append(data["timings"])
            answers[q] = data["choices"][0]["message"]["content"]
    row = {"model": folder.name, "answered": f"{len(timings)}/{len(QUESTIONS)}", "answers": answers,
           "file_mb": int(run["file_bytes"]) / 1e6 if "file_bytes" in run else None,
           "first_word_s": None, "tokens_per_s": None, "peak_mb": None, "problems": []}
    if len(timings) < len(QUESTIONS):
        row["problems"].append("did not answer every question")
    if timings:
        # Slowest first word, because that is the wait staff will notice.
        row["first_word_s"] = max(t["prompt_ms"] for t in timings) / 1000
        row["tokens_per_s"] = statistics.median(t["predicted_per_second"] for t in timings)
        if row["first_word_s"] > MAX_FIRST_WORD_S:
            row["problems"].append("first word too slow")
        if row["tokens_per_s"] < MIN_TOKENS_PER_S:
            row["problems"].append("writes too slowly")
    if "VmHWM_kB" in run:
        row["peak_mb"] = int(run["VmHWM_kB"]) / 1024
        total = device.get("MemTotal_kB")
        if total and int(run["VmHWM_kB"]) > MAX_MEMORY_SHARE * int(total):
            row["problems"].append("uses over half the memory")
    else:
        row["problems"].append("memory not measured")
    return row


def main(folders):
    if not folders:
        sys.exit(__doc__)
    fmt = lambda v: "-" if v is None else f"{v:.1f}"
    for folder in map(Path, folders):
        device = read_kv(folder / "device.txt")
        if not device:
            sys.exit(f"No device.txt in {folder}")
        print(f"\n## {folder.name}\n")
        print(", ".join(f"{k}: {v.strip()}" for k, v in device.items() if v.strip()))
        rows = [summarise_model(d, device) for d in sorted(folder.iterdir()) if d.is_dir()]
        print("\n| Model | File MB | Answered | First word s (slowest) | Tokens/s (median) | Peak memory MB | Result |")
        print("|---|---|---|---|---|---|---|")
        for r in rows:
            verdict = "FAIL: " + "; ".join(r["problems"]) if r["problems"] else "PASS"
            print(f"| {r['model']} | {fmt(r['file_mb'])} | {r['answered']} | {fmt(r['first_word_s'])} | "
                  f"{fmt(r['tokens_per_s'])} | {fmt(r['peak_mb'])} | {verdict} |")
        for r in rows:
            for q, a in r["answers"].items():
                print(f"\n**{r['model']} {q}:** {a}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
