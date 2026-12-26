#!/bin/sh
# Speed and memory trial of the UNTRAINED models. Works in Termux on Android, and in Git Bash.
#   sh run_trial.sh            both models, small one first
#   sh run_trial.sh 0.8B       one model
# Settings: LLAMA_SERVER (program), MODELS_DIR, THREADS, PORT.
set -u
cd "$(dirname "$0")" || exit 1
SERVER=${LLAMA_SERVER:-llama-server}
MODELS_DIR=${MODELS_DIR:-models}
THREADS=${THREADS:-4}
PORT=${PORT:-8099}
CTX=4096
[ $# -eq 0 ] && set -- 0.8B 2B

for tool in curl sha256sum "$SERVER"; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Missing program: $tool"; exit 1; }
done
if curl -s -o /dev/null "http://127.0.0.1:$PORT/health"; then
  echo "Port $PORT is already in use. Set PORT to another number."; exit 1
fi

OUT=results/$(date +%Y%m%d-%H%M%S)
mkdir -p "$OUT" "$MODELS_DIR"
PID=
trap '[ -n "$PID" ] && kill "$PID" 2>/dev/null' EXIT
trap 'exit 130' INT TERM

{
  echo "device=$(getprop ro.product.manufacturer 2>/dev/null) $(getprop ro.product.model 2>/dev/null)"
  echo "android=$(getprop ro.build.version.release 2>/dev/null)"
  echo "chip=$(getprop ro.soc.model 2>/dev/null)"
  echo "system=$(uname -sm)"
  echo "threads=$THREADS"
  grep -E '^(MemTotal|MemAvailable)' /proc/meminfo 2>/dev/null | sed 's/: */_kB=/; s/ kB//'
  "$SERVER" --version 2>&1 | grep -i version | head -1 | sed 's/^/engine=/'
} > "$OUT/device.txt"
cat "$OUT/device.txt"

failed=0
for size in "$@"; do
  case $size in
    2B)   rev=f6d5376be1edb4d416d56da11e5397a961aca8ae
          sum=aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223 ;;
    0.8B) rev=6ab461498e2023f6e3c1baea90a8f0fe38ab64d0
          sum=bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517 ;;
    *) echo "Unknown model: $size (use 0.8B or 2B)"; exit 1 ;;
  esac
  name=Qwen3.5-$size-Q4_K_M.gguf
  file=$MODELS_DIR/$name
  dir=$OUT/$size
  mkdir -p "$dir"

  if ! echo "$sum  $file" | sha256sum -c - >/dev/null 2>&1; then
    echo "Downloading $name (use Wi-Fi)..."
    start=$(date +%s)
    curl -fL --retry 5 -C - -o "$file" "https://huggingface.co/unsloth/Qwen3.5-$size-GGUF/resolve/$rev/$name" \
      || { echo "Download failed. Run this again to continue it."; exit 1; }
    echo "$sum  $file" | sha256sum -c - >/dev/null || { echo "$name is damaged. Delete it and run again."; exit 1; }
    echo "download_seconds=$(($(date +%s) - start))" >> "$dir/run.txt"
  fi
  echo "file_bytes=$(wc -c < "$file" | tr -d ' ')" >> "$dir/run.txt"

  echo "== $size: loading"
  start=$(date +%s)
  "$SERVER" -m "$file" -c $CTX -t "$THREADS" -np 1 --host 127.0.0.1 --port "$PORT" > "$dir/server.log" 2>&1 &
  PID=$!
  ready=no
  while [ $(($(date +%s) - start)) -lt 180 ]; do
    kill -0 "$PID" 2>/dev/null || break
    curl -sf -o /dev/null "http://127.0.0.1:$PORT/health" && { ready=yes; break; }
    sleep 1
  done
  echo "ready=$ready" >> "$dir/run.txt"
  echo "load_seconds=$(($(date +%s) - start))" >> "$dir/run.txt"

  if [ $ready = yes ]; then
    for req in requests/*.json; do
      q=$(basename "$req" .json)
      echo "   $q"
      curl -sf --max-time 300 -H 'Content-Type: application/json' -d @"$req" -o "$dir/$q.json" \
        "http://127.0.0.1:$PORT/v1/chat/completions" || { echo "   FAILED: $q"; echo "failed=$q" >> "$dir/run.txt"; failed=1; }
    done
    # VmHWM counts the mapped model file; RssAnon is memory the phone cannot reclaim.
    grep -E '^(VmHWM|RssAnon)' "/proc/$PID/status" 2>/dev/null | sed 's/:[[:space:]]*/_kB=/; s/ kB//' >> "$dir/run.txt"
  else
    echo "   FAILED: the model did not start. See $dir/server.log"; failed=1
  fi
  kill "$PID" 2>/dev/null; wait "$PID" 2>/dev/null; PID=
done

echo "Finished. Results are in $(pwd)/$OUT"
exit $failed
