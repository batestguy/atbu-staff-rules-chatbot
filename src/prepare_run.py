"""Fill runs/<name>/ with the settings and examples for one training run. Never in git.

    .venv\\Scripts\\python.exe src\\prepare_run.py memory|reader|reader9|numbers|sums|rehearsal 2B 3407 [setting=value ...]
    then, in WSL:  notebooks/run_on_colab.sh train memory-2B-3407
"""
import hashlib
import json
import shutil
import sys

from check_questions import ROOT

REVISION = {"0.8B": "2fc06364715b967f1860aea9cf38778875588b17", "2B": "15852e8c16360a2fea060d615a32b45270f8a8fc"}
SETTINGS = {"memory": {"epochs": 8, "batch": 8, "accumulate": 1, "max_tokens": 1024},
            "reader": {"epochs": 3, "batch": 4, "accumulate": 2, "max_tokens": 2048},
            # Stage 9, on the rules the search returns. Longer prompts, so 2 at a time; 10 of 3,539 were over 3,072 tokens before the declines were filtered.
            "reader9": {"epochs": 2, "batch": 2, "accumulate": 4, "max_tokens": 3072, "untrained_too": True},
            # The same with the number examples added, and one pass (docs/PLAN.md, 2027-01-01). The untrained answers are there already.
            "numbers": {"epochs": 1, "batch": 2, "accumulate": 4, "max_tokens": 3072},
            # The same settings with the sums between braces (docs/PLAN.md, 2027-01-02). The notebook shows their results but does not teach them.
            "sums": {"epochs": 1, "batch": 2, "accumulate": 4, "max_tokens": 3072, "sums": True},
            # src/rehearse_sums.py: 24 invented examples learned by heart, about 300 steps, and the compact version asked too
            "rehearsal": {"epochs": 100, "batch": 2, "accumulate": 4, "max_tokens": 3072, "sums": True, "compact": True, "eval_every": 100}}
DATA = {"memory": ("train", "memory"), "reader": ("train", "reader"), "reader9": ("train_search", "reader"), "numbers": ("train_search_numbers", "reader"), "sums": ("train_search_sums", "reader"), "rehearsal": ("rehearse_sums", "reader")}       # folder and first word of the files
CODE = ("sums.py", "sum_tokens.py")       # goes with a run with sums, so that the notebook uses what was tested here
SHARED = {"rank": 16, "learning_rate": 2e-4, "save_every": 100}


def main():
    kind, size, seed, *changes = sys.argv[1:]
    settings = {**SHARED, **SETTINGS[kind], **{k: json.loads(v) for k, v in (c.split("=") for c in changes)}}
    label = "-".join([kind, size, seed] + [c.replace("=", "") for c in changes])
    out, data = ROOT / "runs" / label, ROOT / "data" / "processed" / DATA[kind][0]
    if (out / "config.json").exists():
        sys.exit(f"{out} already exists. Runs are never overwritten.")
    out.mkdir(parents=True, exist_ok=True)
    sums = {}
    for part in ("train", "practice"):
        shutil.copyfile(data / f"{DATA[kind][1]}_{part}.jsonl", out / f"{part}.jsonl")
        sums[f"{part}.jsonl"] = hashlib.sha256((out / f"{part}.jsonl").read_bytes()).hexdigest()
    config = {"run": label, "kind": kind, "model": f"Qwen/Qwen3.5-{size}", "revision": REVISION[size], "seed": int(seed),
              **settings, "data_sha256": sums}
    if settings.get("sums"):
        config["code"] = {name: (ROOT / "src" / name).read_text(encoding="utf-8") for name in CODE}
    (out / "config.json").write_text(json.dumps(config, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in config.items() if k != "code"}, indent=1))


if __name__ == "__main__":
    main()
