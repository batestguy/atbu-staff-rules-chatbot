"""How Reader learns and writes sums: it writes "{5 May + 4 weeks =", code adds " 2 June}", and Reader goes on. The results are shown in training but not
learned. Used by notebooks/train.ipynb, which gets this file and src/sums.py with the run (src/prepare_run.py). Plan: docs/PLAN.md, 2027-01-02.

An answer is cut at the "=" and behind the closing brace, and each piece is turned into tokens by itself, in training and in use alike. Otherwise one
token could hold the end of what code wrote and the start of what Reader writes, and Reader would meet other tokens than it learned from.
"""
import re

from sums import OPEN, SUM, Unreadable, settle, write_answer

END = "<|im_end|>\n"
ROUNDS = 8      # times an engine may stop at an "=" that is not the end of a sum


def pieces(text):
    """[(piece, is it learned?)]. Joined they are the text again."""
    out, at = [], 0
    for m in SUM.finditer(text):
        cut = m.end(1) + 1
        out += [(text[at:cut], True), (text[cut:m.end()], False)]
        at = m.end()
    return [p for p in [*out, (text[at:], True)] if p[0]]


def ids_of(text, ids):
    """The tokens of an answer, or of its beginning. ids(piece) gives those of one piece."""
    return [i for piece, _ in pieces(text) for i in ids(piece)]


def encode(prompt_ids, answer, ids):
    """One training example: only what Reader has to write itself is learned."""
    tokens, labels = list(prompt_ids), [-100] * len(prompt_ids)
    for piece, learned in pieces(answer + END):
        new = ids(piece)
        tokens += new
        labels += new if learned else [-100] * len(new)
    return {"input_ids": tokens, "attention_mask": [1] * len(tokens), "labels": labels}


def as_staff_saw_it(messages):
    """Earlier answers of a conversation with the results only, as they stood on the screen."""
    return [{**m, "content": SUM.sub(lambda s: s[2].strip(), m["content"])} if m["role"] == "assistant" else m for m in messages]


def sources(messages):
    return " ".join(m["content"] for m in messages if m["role"] == "user")


def at_a_sum(new):
    """Has Reader just written the "=" of a sum? new: what it wrote since it last went on."""
    return new.rstrip().endswith("=") and OPEN.search(new) is not None


def write(go_on, given):
    """{"got": what staff read, "raw": with the braces}, or "refused": why, and then nothing is shown. go_on(so far) as for sums.write_answer."""
    last = [""]
    def one(so_far):
        new = go_on(so_far)
        last[0] = so_far + new
        return new
    try:
        raw = write_answer(one, given).strip()
        return {"got": settle(raw, given)[0], "raw": raw}
    except Unreadable as e:
        return {"got": "", "raw": last[0].strip(), "refused": str(e)}


def with_engine(ask, prompt_ids, ids):
    """go_on() for an engine that can only stop at a word. ask(tokens) gives (text, did it stop at "="?), the "=" itself left out."""
    def go_on(so_far):
        new = ""
        for _ in range(ROUNDS):
            text, stopped = ask([*prompt_ids, *ids_of(so_far + new, ids)])
            new += text + ("=" if stopped else "")
            if not stopped or at_a_sum(new):
                break
        return new
    return go_on
