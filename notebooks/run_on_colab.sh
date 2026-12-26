#!/usr/bin/env bash
# Run a notebook on Colab from WSL, part by part, and copy every save to the laptop as it is made.
#   notebooks/run_on_colab.sh prove_setup            start, or go on after an interruption (just run it again)
# Saves land in runs/<notebook>/ (never in git). Needs the Colab CLI, signed in. The free T4 is used.
set -uo pipefail
cd "$(dirname "$0")/.."
name=$1; session=${SESSION:-atbu-$(echo "$name" | tr _ -)}; out=runs/$name; mkdir -p "$out/parts"
quiet() { grep -v 'new version of Colab\|colab update\|enable_update_check' | sed '/^$/d'; }
alive() { colab status -s "$session" 2>&1 | grep -q 'Hardware'; }

pull() {   # copy each finished save; keep the old copy unless the new one opens properly
    local f
    for f in $(colab ls -s "$session" /content/saved 2>/dev/null | grep -o '[A-Za-z0-9_]*\.\(tar\|json\)\b' | sort -u); do
        colab download -s "$session" "/content/saved/$f" "$out/$f.new" >/dev/null 2>&1 || continue
        case $f in *.tar) tar tf "$out/$f.new" ;; *) python3 -m json.tool "$out/$f.new" ;; esac >/dev/null 2>&1 &&
            mv "$out/$f.new" "$out/$f" || rm -f "$out/$f.new"
    done
}

python3 - "$name" "$out/parts" <<'P'
import json, sys
n = json.load(open(f"notebooks/{sys.argv[1]}.ipynb", encoding="utf-8"))
for i, c in enumerate(x for x in n["cells"] if x["cell_type"] == "code"):
    json.dump({**n, "cells": [c]}, open(f"{sys.argv[2]}/{i:02d}.ipynb", "w", encoding="utf-8"))
P

if ! alive; then
    colab new -s "$session" --gpu T4 2>&1 | quiet
    alive || { echo "No GPU session. Run this again later."; exit 1; }
    rm -f "$out"/done.*
    echo "import os; os.makedirs('/content/saved', exist_ok=True)" | colab exec -s "$session" 2>&1 | quiet
    for f in "$out"/*.tar "$out"/*.json; do
        [ -f "$f" ] && echo "putting back $(basename "$f")" && colab upload -s "$session" "$f" "/content/saved/$(basename "$f")" 2>&1 | quiet
    done
fi

for part in "$out"/parts/[0-9][0-9].ipynb; do
    i=$(basename "$part" .ipynb); [ -f "$out/done.$i" ] && continue
    echo "=== part $i, $(date +%H:%M:%S)"
    ( while sleep 60; do pull; done ) & puller=$!
    colab exec -s "$session" -f "$part" --timeout 7200 2>&1 | quiet | tee "$out/part$i.log" | tail -40
    kill $puller 2>/dev/null; wait $puller 2>/dev/null
    pull
    if grep -q 'Traceback\|Error:' "$out/part$i.log" || ! alive; then
        echo "STOPPED in part $i. Saves are in $out. Run this again to go on."; exit 1
    fi
    touch "$out/done.$i"
done
echo "ALL PARTS DONE. Results are in $out. Release the machine with: colab stop -s $session"
