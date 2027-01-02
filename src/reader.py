"""Reader, the fine-tuned model, as staff will use it: the compact version, in llama.cpp, on an ordinary processor. Used by src/graph.py and src/steps.py.

    .venv\\Scripts\\python.exe src\\reader.py engine                      fetch the engine once (27 MB, into .tools)
    .venv\\Scripts\\python.exe src\\reader.py ask "a question" ...        the fixed steps with Reader and without DeepSeek; nothing leaves the laptop
    .venv\\Scripts\\python.exe src\\reader.py time compact-2B-3408 [n]    speed on n practice questions, and whether the answers are those of Colab's processor

The engine runs beside this program and listens on this computer only. No question is kept: its log, its store of earlier prompts, its chat page and its
list of what it is doing are all off.
"""
import atexit
import hashlib
import json
import platform
import socket
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile

from check_questions import ROOT
from prompts import READER, with_rules

# Made from runs/reader9-2B-3408-epochs1 (src/compact.py). 1,322,981,728 bytes, sha256 5775e73cdb64a6b4d6b9f88ad319564fb28ea65468b5a175a126bd246bd93f88.
# It learned from ATBU text, so it stays on this laptop.
MODEL = ROOT / "models" / "atbu-reader-1-Q4_K_M.gguf"
RELEASE = "b13368"          # the engine of the phone and web trials and of the test on Colab. Another release can give other answers
ENGINE = ROOT / ".tools" / f"llama-{RELEASE}" / "llama-server.exe"
URL = f"https://github.com/ggml-org/llama.cpp/releases/download/{RELEASE}/llama-{RELEASE}-bin-win-cpu-x64.zip"
SHA256 = "6ddc1b22f4d41c191097cb1474e6ccc64d76f006c2b178cb04c61e64cddc103f"
ROOM = 8192                 # tokens for the rules, the question and the answer: the longest practice prompt has 4,135
LONGEST = 256               # tokens of an answer, as in every test of Reader
WRITING, READING = 4, 8     # threads: on the owner's laptop (4 cores) 8 read a third faster than 4, and write no faster
SECONDS = 120               # then the rules are shown without an explanation


class TooLong(Exception):
    pass


def messages(rules, turns, said=()):
    """What Reader was trained on: the rules with the first question, then the chat. said: what the assistant answered to each earlier question.
    If that is not known for all of them, everything the user has said is put as one question."""
    if len(said) != len(turns) - 1 or not all(said):
        turns, said = [" ".join(turns)], []
    chat = [{"role": "system", "content": READER}, {"role": "user", "content": with_rules(rules, turns[0])}]
    for answer, question in zip(said, turns[1:]):
        chat += [{"role": "assistant", "content": answer}, {"role": "user", "content": question}]
    return chat


class Reader:
    """reader(rules, turns, said) gives Reader's words, or "" if it has none to give; then .trouble says why. .last holds the times of the last answer, no words."""

    def __init__(self, model=MODEL, engine=ENGINE, writing=WRITING, reading=READING, seconds=SECONDS, send=None):
        self.seconds, self.trouble, self.last, self.process = seconds, "", {}, None
        self.send = send or self._send
        if not send:
            self._start(model, engine, writing, reading)

    def _start(self, model, engine, writing, reading):
        for needed in (model, engine):
            if not needed.exists():
                raise FileNotFoundError(f"{needed} is missing. See the top of src/reader.py.")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.process = subprocess.Popen(
            [str(engine), "-m", str(model), "-c", str(ROOM), "-np", "1", "-t", str(writing), "-tb", str(reading), "--host", "127.0.0.1", "--port", str(self.port),
             "--cache-ram", "0", "--no-slots", "--no-ui", "--offline", "--log-disable"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        atexit.register(self.close)
        until = time.monotonic() + 120
        while True:
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=2)
                return
            except OSError:
                if self.process.poll() is not None or time.monotonic() > until:
                    self.close()
                    raise RuntimeError("the engine did not start") from None
                time.sleep(0.2)

    def _send(self, body, seconds):
        asked = urllib.request.Request(f"http://127.0.0.1:{self.port}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(asked, timeout=max(seconds, 0.1)) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if b"exceed_context_size" in e.read():
                raise TooLong from None
            raise

    def __call__(self, rules, turns, said=()):
        self.trouble, self.last, until = "", {}, time.monotonic() + self.seconds
        rules = list(rules)
        while rules:
            try:
                got = self.send({"messages": messages(rules, turns, said), "max_tokens": LONGEST, "temperature": 0, "seed": 0, "cache_prompt": False,
                                 "chat_template_kwargs": {"enable_thinking": False}}, until - time.monotonic())
                choice, t = got["choices"][0], got.get("timings") or {}
                text = choice["message"]["content"].strip()
            except TooLong:
                rules.pop()         # the last one is the least likely to matter; the staff member still sees its card
                continue
            except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError) as e:
                self.trouble = f"no answer from the engine ({type(e).__name__})"
                return ""
            self.last = {"rules": len(rules), "read": t.get("prompt_n"), "read_s": t.get("prompt_ms", 0) / 1000, "written": t.get("predicted_n"), "write_s": t.get("predicted_ms", 0) / 1000}
            if choice.get("finish_reason") != "stop":
                self.trouble = "the answer was cut off"
                return ""
            return text
        self.trouble = "the question is too long" if turns else "nothing was asked"
        return ""

    def close(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(10)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def fetch():
    if ENGINE.exists():
        sys.exit(f"{ENGINE} is already there.")
    if platform.system() != "Windows" or platform.machine() != "AMD64":
        sys.exit("This fetches the engine for Windows on an ordinary processor only.")
    ENGINE.parent.mkdir(parents=True, exist_ok=True)
    archive = ENGINE.parent / "engine.zip"
    urllib.request.urlretrieve(URL, archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        archive.unlink()
        sys.exit("The engine file is not the expected one.")
    with zipfile.ZipFile(archive) as z:
        z.extractall(ENGINE.parent)
    archive.unlink()
    print("ready:", ENGINE)


def spread(rows, n):
    """n of the rows, from the shortest prompt to the longest, evenly."""
    rows = sorted(rows, key=lambda r: r["prompt_tokens"])
    return rows if n >= len(rows) else [rows[round(i * (len(rows) - 1) / max(n - 1, 1))] for i in range(n)]


def timed(run, n):
    """Practice questions with the rules they came with, so the search is not in this. Prints numbers only, and saves them with the answers in the run's folder."""
    from compact import same_outcome
    out = ROOT / "runs" / run
    chats = [json.loads(line)["messages"] for line in open(out / "practice.jsonl", encoding="utf-8")]
    before, rows = json.loads((out / "compact_cpu.json").read_text(encoding="utf-8")), []
    with Reader() as reader:
        for b in spread(before, n):
            began = time.monotonic()
            got = reader.send({"messages": chats[b["row"]][:-1], "max_tokens": LONGEST, "temperature": 0, "seed": 0, "cache_prompt": False,
                               "chat_template_kwargs": {"enable_thinking": False}}, 600)
            t, text = got["timings"], got["choices"][0]["message"]["content"].strip()
            assert got["usage"]["prompt_tokens"] == b["prompt_tokens"], "the prompt is not the one of the test on Colab"
            rows.append({"row": b["row"], "got": text, "prompt_tokens": b["prompt_tokens"], "tokens": t["predicted_n"], "seconds": time.monotonic() - began,
                         "read_s": t["prompt_ms"] / 1000, "write_s": t["predicted_ms"] / 1000, "same_words": text == b["got"], "same_outcome": same_outcome(text, b["got"])})
            print(f"{len(rows):3} of {min(n, len(before))}: {b['prompt_tokens']:5} read in {rows[-1]['read_s']:5.1f} s, {t['predicted_n']:3} written in {rows[-1]['write_s']:4.1f} s, "
                  f"{'same words' if rows[-1]['same_words'] else 'same rules or decline' if rows[-1]['same_outcome'] else 'OTHER OUTCOME'}", flush=True)
    s = sorted(r["seconds"] for r in rows)
    print(f"\n{len(rows)} questions: typical {statistics.median(s):.0f} s, nine in ten within {s[int(0.9 * (len(s) - 1))]:.0f} s, longest {s[-1]:.0f} s")
    print(f"reads {sum(r['prompt_tokens'] for r in rows) / sum(r['read_s'] for r in rows):.0f} tokens a second, writes {sum(r['tokens'] for r in rows) / sum(r['write_s'] for r in rows):.1f}")
    print(f"against Colab's processor: word for word the same {sum(r['same_words'] for r in rows)}, the same rules or a decline too {sum(r['same_outcome'] for r in rows)}")
    if len(rows) == len(before):
        (out / "laptop_cpu.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")


def ask(turns):
    from graph import our_search, printed
    from steps import answer
    search, _ = our_search()
    with Reader() as reader:
        began = time.monotonic()
        got = answer(turns, search, reader)
        print(f"{time.monotonic() - began:.1f} s in all; Reader: {reader.trouble or reader.last}")
        printed(got)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    what, rest = (sys.argv + [""])[1], sys.argv[2:]
    if what == "engine":
        fetch()
    elif what == "ask" and rest:
        ask(rest)
    elif what == "time" and rest:
        timed(rest[0], int(rest[1]) if len(rest) > 1 else 10**6)
    else:
        sys.exit(__doc__)
