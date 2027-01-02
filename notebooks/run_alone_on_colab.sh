#!/usr/bin/env bash
# Run a whole notebook on Colab by itself, for a weak internet line. The machine works on its own; the laptop only looks in
# with short calls that can be tried again. (run_on_colab.sh holds one long connection, which hangs when the line drops.)
#   notebooks/run_alone_on_colab.sh tune_search search-2     start, or go on after any interruption (run the same line again)
# Saves land in runs/<run>/ (never in git), what the notebook prints in runs/<run>/run-<start>.log. The free T4 is used.
set -uo pipefail
cd "$(dirname "$0")/.."
notebook=$1; run=${2:-$1}; out=runs/${run:?}; mkdir -p "$out"
log=run-$(date +%m%d-%H%M).log      # one for each start, so a new machine never replaces what the last one printed
session=${SESSION:-atbu-$(echo "$run" | tr '_.' '--' | tr 'A-Z' 'a-z')}
alive() { timeout 30 colab status -s "$session" 2>&1 | grep -q 'Hardware'; }
renew() { timeout 60 python3 notebooks/renew_colab_pass.py "$session" >/dev/null 2>&1; }   # the access pass lasts an hour; the CLI renews it too since 0.8.1
stop() { echo "STOPPED: $1. Run the same line again to go on."; exit 1; }
again() { for wait in 3 5 10 20 40 60 0; do "$@" && return 0; sleep $wait; renew; done; return 1; }
get() { timeout "${3:-60}" colab download -s "$session" "/content/saved/$1" "$2.new" </dev/null >/dev/null 2>&1 && [ -s "$2.new" ]; }
put() {    # the CLI can fail without saying so in its exit code, so read its words too
    local said; said=$(timeout 200 colab upload -s "$session" "$1" "/content/saved/$(basename "$1")" </dev/null 2>&1) && ! grep -qi 'failed\|error' <<<"$said"
}
ask() { grep -q "$1" <<<"$(timeout 45 colab exec -s "$session" 2>&1 <<<"$2")"; }     # run a few lines there; they must print the word

pull() {   # index.json lists each finished save with its checksum: copy what is new, and keep it only if it is whole
    get index.json "$out/index" || return 1
    python3 -c 'import json,sys; [print(v, k) for k, v in sorted(json.load(open(sys.argv[1])).items(), key=lambda x: x[0].endswith(".tar"))]' "$out/index.new" 2>/dev/null |
    while read -r sum f; do
        [ -f "$out/$f" ] && echo "$sum  $out/$f" | sha256sum -c --status && continue
        get "$f" "$out/$f" $([[ $f = *.tar ]] && echo 1200 || echo 240) && echo "$sum  $out/$f.new" | sha256sum -c --status 2>/dev/null && mv "$out/$f.new" "$out/$f" && echo "$(date +%H:%M) saved on the laptop: $f"
    done
}
whole() { python3 - "$out" <<'P'
import hashlib, json, os, sys
out = sys.argv[1]
for name, sum in json.load(open(f"{out}/index.new")).items():
    if not os.path.exists(f"{out}/{name}") or hashlib.sha256(open(f"{out}/{name}", "rb").read()).hexdigest() != sum:
        sys.exit(1)
P
}

if ! alive && ! { sleep 10; renew; alive; }; then
    timeout 300 colab new -s "$session" --gpu T4 2>&1 | grep -v "new version of Colab\|colab update\|enable_update_check\|OS keyring\|^$" | tail -4 | cut -c1-300
    alive || stop "no GPU session"
    rm -f "$out/sent.txt"
fi
renew
if [ ! -f "$out/sent.txt" ]; then
    again ask 'folder ready' "import os; os.makedirs('/content/saved', exist_ok=True); print('folder ready')" || stop "the machine does not answer"
    python3 - "$notebook" "$out" <<'P'
import json, sys
n = json.load(open(f"notebooks/{sys.argv[1]}.ipynb", encoding="utf-8"))
n["cells"] = [c for c in n["cells"] if c["cell_type"] == "code"]
n["cells"].append({**n["cells"][-1], "source": ["os.path.exists('saved/index.json') or open('saved/index.json', 'w').write('{}')\n", "open('saved/whole.txt', 'w').write('yes')"], "outputs": []})   # reached only if every part ran
json.dump(n, open(f"{sys.argv[2]}/run.ipynb", "w", encoding="utf-8"))
P
    for f in "$out"/run.ipynb "$out"/*.jsonl "$out"/*.json "$out"/*.npz "$out"/*.tar; do
        [ -f "$f" ] || continue
        echo "sending $(basename "$f")"
        again put "$f" || stop "$(basename "$f") could not be sent"
    done
    : > "$out/sent.txt"
fi

# The notebook's own kernel does the work and goes on when a connection ends. Safe to ask twice: the second waits its turn, and does nothing
# if the run has ended well.
get started.txt "$out/started" || again ask 'under way' "
import os, subprocess
if not os.path.exists('/content/saved/whole.txt'):
    open('/content/saved/started.txt', 'w').write('yes')
    print('under way', flush=True)
    subprocess.run(['bash', '-c', 'rm -f saved/ended.txt; ipython --colors=NoColor saved/run.ipynb > saved/run.log 2>&1 < /dev/null; '
        '[ -f saved/whole.txt ] && echo well > saved/ended.txt || { rm -f saved/started.txt; echo badly > saved/ended.txt; }'], cwd='/content')
else:
    print('under way')" || stop "the machine does not answer"
rm -f "$out/started.new"
echo "$(date +%H:%M) under way on the machine"

# Colab took back three machines, each about 20 minutes after the last live connection to the kernel closed (seen three times on 2026-12-29, the cause
# is not confirmed), whatever the kernel was doing, twice with the CLI's keep-alive working. So one is kept open, and opened again every 5 minutes in case the line has silently cut it.
: > "$out/attached"
( while [ -f "$out/attached" ]; do timeout 330 colab exec -s "$session" --timeout 300 >/dev/null 2>&1 <<<"pass"; sleep 10; done ) & holder=$!
trap 'rm -f "$out/attached"; pkill -P $holder; kill $holder 2>/dev/null' EXIT

missed=0; round=0; most=${MOST_HOURS:-5}
while sleep 40; do
    round=$((round+1)); [ $((round % 15)) = 0 ] && renew
    # On 2026-12-29 WSL lost sight of drive D half way: nothing could be saved any more, and it looked like a dead internet line.
    [ -e "$out/attached" ] || stop "this side can no longer see $out (if /mnt/d says 'No such device', restart WSL); the machine is still going"
    if pull; then missed=0; else missed=$((missed+1)); renew; fi
    get run.log "$out/$log" && mv "$out/$log.new" "$out/$log" && missed=0
    if get ended.txt "$out/ended"; then
        how=$(cat "$out/ended.new"); rm -f "$out/ended.new"
        [ "$how" = well ] || { tail -30 "$out/$log"; stop "the notebook ended with an error"; }
        pull && whole && break
    fi
    if [ $((round % 5)) = 0 ] && timeout 60 python3 notebooks/renew_colab_pass.py "$session" 2>&1 | grep -q 'no longer has'; then
        stop "Colab took the machine back"
    fi
    [ $SECONDS -ge $((most * 3600)) ] && stop "still not finished after $most hours"
    [ $missed -ge 45 ] && stop "no answer from the machine for a long time"
done
echo "ALL PARTS DONE. Results are in $out. Release the machine with: colab stop -s $session"
