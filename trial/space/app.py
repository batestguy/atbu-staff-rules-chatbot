"""Speed trial of the untrained models on a free ZeroGPU Space.

Compares two ways of serving: full-size weights on the shared GPU, and the compact
phone file on the Space's CPU. Test rules are invented; nothing here is from ATBU.
"""
import hashlib
import json
import os
import subprocess
import tarfile
import threading
import time
import urllib.request
from pathlib import Path

import spaces  # must be imported before torch
import gradio as gr
import torch
from huggingface_hub import hf_hub_download
from transformers import AutoModelForImageTextToText, AutoTokenizer, TextIteratorStreamer

HERE = Path(__file__).resolve().parent
REQUESTS = HERE / "requests" if (HERE / "requests").exists() else HERE.parent / "requests"
QUESTIONS = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(REQUESTS.glob("*.json"))}
SIZES = os.environ.get("TRIAL_SIZES", "0.8B,2B").split(",")
DEVICE = os.environ.get("TRIAL_DEVICE", "cuda")
PORT = 8099
# Older processors are extremely slow in bfloat16, so local tests without a GPU use float32.
DTYPE = torch.float32 if DEVICE == "cpu" else torch.bfloat16

FULL_REVISION = {"0.8B": "2fc06364715b967f1860aea9cf38778875588b17",
                 "2B": "15852e8c16360a2fea060d615a32b45270f8a8fc"}
COMPACT_REVISION = {"0.8B": "6ab461498e2023f6e3c1baea90a8f0fe38ab64d0",
                    "2B": "f6d5376be1edb4d416d56da11e5397a961aca8ae"}
ENGINE_URL = "https://github.com/ggml-org/llama.cpp/releases/download/b13368/llama-b13368-bin-ubuntu-x64.tar.gz"
ENGINE_SHA256 = "20bc773e5520fd593df1cd7f51d9845f4b7e565296fbda940db739727358ba83"

# ZeroGPU wants models placed on the GPU at start-up, not inside the decorated function.
TOKENIZERS, MODELS = {}, {}
for size in SIZES:
    repo = f"Qwen/Qwen3.5-{size}"
    TOKENIZERS[size] = AutoTokenizer.from_pretrained(repo, revision=FULL_REVISION[size])
    MODELS[size] = AutoModelForImageTextToText.from_pretrained(
        repo, revision=FULL_REVISION[size], dtype=DTYPE).to(DEVICE)


@spaces.GPU(duration=60)
def generate_all(size):
    """Answer every question in one GPU visit; returns (name, answer, first word s, tokens/s)."""
    tok, model, out = TOKENIZERS[size], MODELS[size], []
    for name, req in QUESTIONS.items():
        inputs = tok.apply_chat_template(req["messages"], add_generation_prompt=True, enable_thinking=False,
                                         return_tensors="pt", return_dict=True).to(model.device)
        streamer = TextIteratorStreamer(tok, skip_prompt=True, skip_special_tokens=True)
        result = {}

        def run():
            try:
                result["ids"] = model.generate(**inputs, max_new_tokens=req["max_tokens"],
                                               do_sample=False, streamer=streamer)
            except Exception as err:
                result["error"] = err
                streamer.end()

        start = time.perf_counter()
        worker = threading.Thread(target=run)
        worker.start()
        first, parts = None, []
        for text in streamer:
            if text and first is None:
                first = time.perf_counter() - start
            parts.append(text)
        worker.join()
        if "error" in result:
            raise result["error"]
        total = time.perf_counter() - start
        n = result["ids"].shape[1] - inputs["input_ids"].shape[1]
        first = total if first is None else first
        out.append((name, "".join(parts), first, (n - 1) / (total - first) if total > first else 0.0))
    return out


def engine_path():
    """Download and unpack the llama.cpp server once, checking its checksum."""
    override = os.environ.get("LLAMA_SERVER")
    if override:
        return override
    target = Path("/tmp/llama-engine")
    server = target / "llama-b13368" / "llama-server"
    if not server.exists():
        data = urllib.request.urlopen(ENGINE_URL, timeout=120).read()
        if hashlib.sha256(data).hexdigest() != ENGINE_SHA256:
            raise RuntimeError("The engine download does not match its checksum")
        target.mkdir(exist_ok=True)
        archive = target / "engine.tar.gz"
        archive.write_bytes(data)
        with tarfile.open(archive) as tar:
            tar.extractall(target, filter="data")
    return str(server)


def cpu_limit():
    """Processors this Space may use. The machine is shared, so os.cpu_count() can be far too high."""
    try:
        quota, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        if quota != "max":
            return max(1, int(quota) // int(period))
    except (OSError, ValueError):
        pass
    return min(os.cpu_count() or 4, 8)


def compact_all(size):
    """Same questions, compact phone file, CPU only."""
    model = hf_hub_download(f"unsloth/Qwen3.5-{size}-GGUF", f"Qwen3.5-{size}-Q4_K_M.gguf",
                            revision=COMPACT_REVISION[size])
    base = f"http://127.0.0.1:{PORT}"
    server = subprocess.Popen([engine_path(), "-m", model, "-c", "4096", "-np", "1",
                               "-t", str(cpu_limit()), "--host", "127.0.0.1",
                               "--port", str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(180):
            if server.poll() is not None:
                raise RuntimeError("The compact model did not start")
            try:
                urllib.request.urlopen(base + "/health", timeout=2)
                break
            except OSError:
                time.sleep(1)
        else:
            raise RuntimeError("The compact model took too long to start")
        out = []
        for name, req in QUESTIONS.items():
            request = urllib.request.Request(base + "/v1/chat/completions", json.dumps(req).encode(),
                                             {"Content-Type": "application/json"})
            data = json.load(urllib.request.urlopen(request, timeout=300))
            t = data["timings"]
            out.append((name, data["choices"][0]["message"]["content"], t["prompt_ms"] / 1000,
                        t["predicted_per_second"]))
        return out
    finally:
        server.terminate()
        server.wait()


def run_trial(size, way):
    start = time.perf_counter()
    try:
        rows = generate_all(size) if way == "GPU, full size" else compact_all(size)
    except Exception as err:
        raise gr.Error(f"The trial failed: {err}")
    note = f"{size}, {way}: {time.perf_counter() - start:.1f} seconds in all, including any queue and loading."
    if way != "GPU, full size":
        note += f" Threads: {cpu_limit()} of {os.cpu_count()} processors."
    return note, [[n, round(f, 2), round(s, 1), a] for n, a, f, s in rows]


with gr.Blocks(title="Small model speed trial") as demo:
    gr.Markdown("# Small model speed trial\nUntrained models. The rules in the questions are invented, not real.")
    size = gr.Radio(SIZES, value=SIZES[0], label="Model size")
    way = gr.Radio(["GPU, full size", "CPU, compact phone file"], value="GPU, full size", label="How it runs")
    button = gr.Button("Run the trial", variant="primary")
    note = gr.Textbox(label="Total time", interactive=False)
    table = gr.Dataframe(headers=["Question", "First word (s)", "Tokens per second", "Answer"],
                         label="Results", wrap=True, interactive=False)
    button.click(run_trial, [size, way], [note, table], concurrency_limit=1, api_name="run")

if __name__ == "__main__":
    demo.launch()
