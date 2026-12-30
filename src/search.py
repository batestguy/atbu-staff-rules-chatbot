"""Find the rules that answer a question: word search and meaning search, merged by rank. This is the RAG part.

    .venv\\Scripts\\python.exe src\\search.py "How many days of casual leave do I get?" [--staff]

It searches all eight documents, or with --staff only the two staff rule books.

Word search is BM25. Meaning search compares vectors from bge-small-en-v1.5, trained further on our practice questions (runs on the processor).
Then a small model reads the question together with each of the first 15 rules and helps to put them in order; that takes about a second.
The phone app must give the same rules, so keep every step here simple enough to copy. How well it does: src/phrasings_full.py score phrasings-1.
"""
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict

import numpy as np

from check_questions import ROOT

PROCESSED = ROOT / "data" / "processed"
PLAIN_MODEL = ROOT / "models" / "bge-small-en-v1.5"      # BAAI/bge-small-en-v1.5, revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a, MIT
# In use: the same model after training on our practice questions (runs/search-2-final: 3 passes, one wrong rule beside each right one).
# onnx/model.onnx is 133,824,117 bytes, sha256 dce4299e205bae479816160bb39b72f44393f2727b87c80f68962c3c37e16324. It learned from ATBU text, so it stays on this laptop.
# The way back: MODEL = PLAIN_MODEL and WEIGHTS = (1, 1).
MODEL, WEIGHTS = ROOT / "models" / "atbu-search-1", (1, 3)      # meaning search counts three times (docs/PLAN.md, 2026-12-29)
# In use: a small re-ranker trained on our practice questions (runs/rerank-1-final; from cross-encoder/ettin-reranker-32m-v1, revision b33e5ceb5110773ea9cf5e00c9bedc83a8c2afdd,
# Apache 2.0). It puts the first few rules found in a new order. onnx/model.onnx is 128,938,997 bytes, sha256 2b0cca1f9b416a8f4f2b46ad7cbe4e18d097fcf57fec9c70097b620cca27c0d6.
# It learned from ATBU text too, so it stays on this laptop. The way back: RERANKER = None.
RERANKER, READ_AGAIN = ROOT / "models" / "atbu-rerank-1", 15    # how many rules it reads (docs/PLAN.md, 2026-12-29)
PHRASINGS = True    # word search also looks in the everyday phrasings of each rule (src/phrasings.py; docs/PLAN.md, 2026-12-30). The way back: False
ASK = "Represent this sentence for searching relevant passages: "      # bge's own words before a question, never before a rule
STOP = set("a an and are as at be by can do does for from get have how i if in is it many me much my of on or our the they to up we "
           "what when who will with you your".split())
K1, B = 1.2, 0.75
RRF = 60            # the usual constant for merging by rank
DEPTH = 50          # how far down each list the merge looks
MAX_TOKENS = 512


def stem(word):
    """day and days, leave, leaves and leaving, duty and duties come out the same."""
    if word.endswith("ies") and len(word) > 4:
        word = word[:-3] + "y"
    elif word.endswith("s") and len(word) > 3 and not word.endswith(("ss", "us", "is")):
        word = word[:-1]
    for end in ("ing", "ed"):
        if word.endswith(end) and len(word) - len(end) > 3:
            word = word[:-len(end)]
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


def terms(text):
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def searched_text(clause):
    """What a rule is found by: its titles and the words it depends on, as well as its own."""
    return " ".join(clause.get(k) or "" for k in ("chapter_title", "section_title", "lead_in", "text"))


def query(user_turns):
    """A follow-up such as 'and for junior staff?' means nothing alone, so search everything the user has said in this chat."""
    return " ".join(user_turns)


def can_be_shown(clause):
    return clause["kind"] in ("clause", "table") and not clause["off_page"] and not clause.get("doubtful")


class WordSearch:
    def __init__(self, texts):
        counts = [Counter(terms(t)) for t in texts]
        sizes = [sum(c.values()) for c in counts]
        mean, seen = sum(sizes) / len(sizes), Counter(w for c in counts for w in c)
        self.weights = defaultdict(list)
        for i, c in enumerate(counts):
            for w, n in c.items():
                rarity = math.log(1 + (len(texts) - seen[w] + 0.5) / (seen[w] + 0.5))
                self.weights[w].append((i, rarity * n * (K1 + 1) / (n + K1 * (1 - B + B * sizes[i] / mean))))

    def ranked(self, question, depth=DEPTH):
        scores = Counter()
        for w in sorted(set(terms(question))):
            for i, x in self.weights.get(w, ()):
                scores[i] += x
        return [i for i, _ in sorted(scores.items(), key=lambda s: (-round(s[1], 9), s[0]))[:depth]]


class Embedder:
    """bge-small through onnxruntime: the first position of the last layer, scaled to length 1."""

    def __init__(self, folder=MODEL, threads=2):
        import onnxruntime
        from tokenizers import Tokenizer
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        self.model = onnxruntime.InferenceSession(str(folder / "onnx" / "model.onnx"), options, providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(MAX_TOKENS)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        # Names the vectors made by this model in this way, so another model or setting never gets them by mistake
        self.label = "first-" + str(MAX_TOKENS) + "-" + hashlib.sha256((folder / "onnx" / "model.onnx").read_bytes()).hexdigest()[:12]
        self.inputs = {i.name for i in self.model.get_inputs()}

    def __call__(self, texts, batch=16):
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))      # like lengths together, so little time goes on padding
        out = [None] * len(texts)
        for at in range(0, len(order), batch):
            some = order[at:at + batch]
            coded = self.tokenizer.encode_batch([texts[i] for i in some])
            feed = {"input_ids": [c.ids for c in coded], "attention_mask": [c.attention_mask for c in coded],
                    "token_type_ids": [c.type_ids for c in coded]}
            first = self.model.run(None, {k: np.array(v, dtype=np.int64) for k, v in feed.items() if k in self.inputs})[0][:, 0]
            for i, v in zip(some, first / np.linalg.norm(first, axis=1, keepdims=True)):
                out[i] = v
        return np.array(out, dtype=np.float32)


def cached_vectors(texts, embed, folder, label="rules", part=200):
    """Vectors take a while to make, so keep them, under a name that changes when the model, its settings or any wording does. They are kept
    in parts, so a change in one document does not mean making all of them again."""
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for i in range(0, len(texts), part):
        some = texts[i:i + part]
        path = folder / f"{label}-{hashlib.sha256(chr(0).join([embed.label, *some]).encode()).hexdigest()[:16]}.npy"
        if not path.exists():
            np.save(path, embed(some))
        out.append(np.load(path))
    return np.concatenate(out)


def merge(*lists, weights=None, k=RRF):
    """Reciprocal rank fusion: a rule scores weight/(k + place) in each list, every weight 1 unless given. Equal scores keep the order of the first list."""
    scores = defaultdict(float)
    for ranked, weight in zip(lists, weights or [1] * len(lists), strict=True):
        for place, i in enumerate(ranked, 1):
            scores[i] += weight / (k + place)
    return sorted(scores, key=lambda i: -scores[i])


def new_order(found, scores, how):
    """found: rule ids as the search gave them. scores: the re-ranker's, in the same order. Equal scores keep the order of the search."""
    read_again = [found[i] for i in np.argsort(-np.asarray(scores)[:len(found)], kind="stable")]
    return read_again if how == "alone" else merge(found, read_again)


def first_few(found, scores, n, how="with search"):
    """Only the first n are read again; the rest stay where the search put them."""
    return new_order(found[:n], scores[:n], how) + found[n:]


class SecondReading:
    """The re-ranker: reads the question together with one rule at a time and gives each a score. One at a time is the fastest way on this laptop."""

    def __init__(self, folder, threads=2):
        import onnxruntime
        from tokenizers import Tokenizer
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        self.model = onnxruntime.InferenceSession(str(folder / "onnx" / "model.onnx"), options, providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.no_padding()
        self.tokenizer.enable_truncation(MAX_TOKENS)

    def __call__(self, question, texts):
        coded = [self.tokenizer.encode(question, t) for t in texts]
        return [float(self.model.run(None, {"input_ids": np.array([c.ids], dtype=np.int64), "attention_mask": np.array([c.attention_mask], dtype=np.int64)})[0][0]) for c in coded]


class Search:
    """words, meaning or both. Give an embedder only when meaning is wanted."""

    def __init__(self, clauses, embed=None, vectors=None, weights=(1, 1), second=None, phrasings=None):
        self.second = second        # the second reading, used when both searches are
        self.weights = weights      # of word search and meaning search, when both are used
        self.clauses = [c for c in clauses if can_be_shown(c)]
        self.texts = texts = [searched_text(c) for c in self.clauses]
        more = phrasings(self.clauses) if phrasings else [()] * len(texts)      # for word search only: meaning search and the second reading see the rule itself
        self.words, self.embed = WordSearch([" ".join([t, *some]) for t, some in zip(texts, more, strict=True)]), embed
        self.vectors = None if embed is None else embed(texts) if vectors is None else vectors(texts, embed)

    def by_meaning(self, question, depth=DEPTH, asked=None):
        asked = self.embed([ASK + question])[0] if asked is None else asked
        return np.argsort(-(self.vectors @ asked), kind="stable")[:depth].tolist()

    def ranked(self, question, how="both", asked=None, second=True):
        """second=False leaves out the second reading, for the manager's own searches: it reads the rules itself."""
        if how == "words":
            return self.words.ranked(question)
        near = self.by_meaning(question, asked=asked)
        if how == "meaning":
            return near
        found = merge(self.words.ranked(question), near, weights=self.weights)
        return first_few(found, self.second(question, [self.texts[i] for i in found[:READ_AGAIN]]), READ_AGAIN) if self.second and second else found

    def find(self, user_turns, n=5, how=None):
        how = how or ("both" if self.embed else "words")
        return [self.clauses[i] for i in self.ranked(query(user_turns), how)[:n]]


def documents(staff_only=False):
    """The files to search. The first locked test is run on the staff rules only, the second on everything (docs/PLAN.md)."""
    return ["clauses.jsonl"] + ([] if staff_only else sorted(f"more/{p.name}" for p in (PROCESSED / "more").glob("*.jsonl")))


def ready(clause):
    """The new documents carry checked_by_ai. A clause of theirs that has not been compared with its page is left out."""
    return clause.get("checked_by_ai", True)


def read_clauses(files):
    return [c for f in files for c in map(json.loads, (PROCESSED / f).read_text(encoding="utf-8").splitlines()) if ready(c)]


def open_search(staff_only=False):
    from phrasings import read_phrasings        # here, because it uses this file
    return Search(read_clauses(documents(staff_only)), Embedder(), lambda texts, embed: cached_vectors(texts, embed, PROCESSED / "vectors"), WEIGHTS,
                  SecondReading(RERANKER) if RERANKER else None, read_phrasings if PHRASINGS else None)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    from prompts import name
    for c in open_search("--staff" in sys.argv).find([a for a in sys.argv[1:] if a != "--staff"]):
        print(name(c), "|", f"({c['label']}) |" if c.get("label") else "", " ".join(c["text"].split())[:150])
