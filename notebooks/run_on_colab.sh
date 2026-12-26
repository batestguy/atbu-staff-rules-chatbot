#!/usr/bin/env bash
# Run a notebook on Colab from WSL, part by part, and copy every save to the laptop as it is made.
#   notebooks/run_on_colab.sh prove_setup              start, or go on after an interruption (run the same line again)
#   notebooks/run_on_colab.sh train memory-2B-3407     the same for a run made by src/prepare_run.py
# Saves land in runs/<run>/ (never in git). Needs the Colab CLI, signed in. The free T4 is used.
set -uo pipefail
cd "$(dirname "$0")/.."
notebook=$1; run=${2:-$1}; out=runs/${run:?}; mkdir -p "$out/parts"
session=${SESSION:-atbu-$(echo "$run" | tr '_.' '--' | tr 'A-Z' 'a-z')}
quiet() { grep -v 'new version of Colab\|colab update\|enable_update_check' | sed '/^$/d'; }
alive() { colab status -s "$session" 2>&1 | grep -q 'Hardware'; }

pull() {   # index.json lists each finished save with its checksum: copy what is new, and keep it only if it is whole
    colab download -s "$session" /content/saved/index.json "$out/index.new" >/dev/null 2>&1 || return 0
    python3 -c 'import json,sys; [print(v, k) for k, v in json.load(open(sys.argv[1])).items()]' "$out/index.new" 2>/dev/null |
    while read -r sum f; do
        [ -f "$out/$f" ] && echo "$sum  $out/$f" | sha256sum -c --status && continue
        colab download -s "$session" "/content/saved/$f" "$out/$f.new" >/dev/null 2>&1
        echo "$sum  $out/$f.new" | sha256sum -c --status 2>/dev/null && mv "$out/$f.new" "$out/$f" && echo "saved on the laptop: $f"
    done
}

python3 - "$notebook" "$out/parts" <<'P'
import json, sys
n = json.load(open(f"notebooks/{sys.argv[1]}.ipynb", encoding="utf-8"))
for i, c in enumerate(x for x in n["cells"] if x["cell_type"] == "code"):
    json.dump({**n, "cells": [c]}, open(f"{sys.argv[2]}/{i:02d}.ipynb", "w", encoding="utf-8"))
P

if ! alive; then
    colab new -s "$session" --gpu T4 2>&1 | quiet
    alive || { echo "No GPU session. Run this again later."; exit 1; }
    : > "$out/done.txt"
    echo "import os; os.makedirs('/content/saved', exist_ok=True)" | colab exec -s "$session" 2>&1 | quiet
    for f in "$out"/*.jsonl "$out"/*.tar "$out"/*.json; do
        [ -f "$f" ] || continue
        echo "putting back $(basename "$f")"
        colab upload -s "$session" "$f" "/content/saved/$(basename "$f")" 2>&1 | quiet
    done
fi

for part in "$out"/parts/[0-9][0-9].ipynb; do
    i=$(basename "$part" .ipynb); grep -qx "$i" "$out/done.txt" 2>/dev/null && continue
    echo "=== part $i, $(date +%H:%M:%S)"
    ( while sleep 45; do pull; done ) & puller=$!
    colab exec -s "$session" -f "$part" --timeout 14400 2>&1 | quiet | tee "$out/part$i.log" | tail -40
    kill $puller 2>/dev/null; wait $puller 2>/dev/null
    pull
    if grep -q 'Traceback\|Error:' "$out/part$i.log" || ! alive; then
        echo "STOPPED in part $i. Saves are in $out. Run the same line again to go on."; exit 1
    fi
    echo "$i" >> "$out/done.txt"
done
echo "ALL PARTS DONE. Results are in $out. Release the machine with: colab stop -s $session"
