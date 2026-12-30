"""Everyday phrasings stored with each rule: questions that staff might type, so that a rule is found by plain words too. docs/PLAN.md, 2026-12-30.

    .venv\\Scripts\\python.exe src\\phrasings.py try        two invented rules, to see that the connection and the instructions work
    .venv\\Scripts\\python.exe src\\phrasings.py make       DeepSeek writes them, one rule at a time; run it again to go on after an interruption
                                                           (make now: also in the hours when DeepSeek costs double)
    .venv\\Scripts\\python.exe src\\phrasings.py check      throws out the bad ones and prints 50 at random to be read
    .venv\\Scripts\\python.exe src\\phrasings.py look       the first look: does the search find more on the practice questions?

The rule text is sent to DeepSeek with the owner's permission of 2026-12-30. The writer sees one rule with its titles and nothing else: never a
practice question or a test question. The output holds ATBU wording, so it stays in data/processed/phrasings/ (never in git).
"""
import hashlib
import json
import os
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np

from check_questions import ROOT, numbers, words
from prompts import BOOK
from search import ASK, DEPTH, PLAIN_MODEL, PROCESSED, WEIGHTS, Embedder, WordSearch, cached_vectors, can_be_shown, documents, merge, read_clauses, searched_text

OUT = PROCESSED / "phrasings"
URL, MODEL = "https://api.deepseek.com/chat/completions", "deepseek-flash"      # served by DeepSeek-V4.1-Flash-1214 on 2026-12-30, by their price page
EACH, SAMPLE, SEED, AT_ONCE = 5, 50, 3407, 16
PRICE = {"in": 0.15, "again": 0.003, "out": 0.60}      # dollars for a million tokens outside the dear hours, 2026-12-30
SETTINGS = ("words", "meaning", "both")     # where the phrasings are used, simplest first
ENOUGH, READ = 0.01, 15                     # the first look must add this much among the rules the re-ranker reads
INSTRUCTIONS = f"""You help the staff of a Nigerian university to find the right rule. You are given one rule from a rule book. Write {EACH} different questions that someone might type into a search box when this rule holds the answer.

The person asking has never seen the rule book and does not know its official terms.
- Use plain, everyday words. Where the rule uses an official or legal term, say it the way people say it in conversation.
- Make them differ in wording and in length: one of only a few words, one that describes the person's own situation, and the others as ordinary questions.
- Each question must be answered by this rule, by what it says and not only by its topic.
- Do not give the answer away in the question. Do not mention section numbers or the name of the document.
- Use a number only if it is in the rule.
- Write in English. If the rule is about students, a student or a supervisor may be asking.

Reply in json, like this: {{"questions": ["...", "..."]}}"""
INVENTED = [{"id": "invented:1", "doc_id": "", "chapter_title": "Harbour services", "section_title": "Berthing of vessels", "lead_in": "",
             "text": "The proprietor of a vessel remaining at the quay beyond 6 hours shall remit a surcharge of N50 to the Harbour Master prior to departure."},
            {"id": "invented:2", "doc_id": "", "chapter_title": "Harbour services", "section_title": "Conduct", "lead_in": "The following shall be prohibited:",
             "text": "the feeding of gulls within the precincts of the ferry terminal"}]


def shown_rules():
    return [c for c in read_clauses(documents()) if can_be_shown(c)]


def shown_to_writer(rule):
    lines = (("Document", BOOK.get(rule["doc_id"])), ("Chapter", rule["chapter_title"]), ("Title", rule["section_title"]), ("Comes under", rule["lead_in"]), ("Rule", rule["text"]))
    return "\n".join(f"{k}: {v if k == 'Rule' else ' '.join(v.split())}" for k, v in lines if v)


def stamp(rule):
    """Changes when what the writer was shown changes, or the instructions."""
    return hashlib.sha256((INSTRUCTIONS + chr(0) + shown_to_writer(rule)).encode()).hexdigest()[:16]


def dear(now):
    """DeepSeek charges double on weekdays from 01:00 to 04:00 and 06:00 to 10:00 UTC."""
    return now.weekday() < 5 and (1 <= now.hour < 4 or 6 <= now.hour < 10)


def read_reply(text):
    """The questions in a reply, or None if it is not what was asked for."""
    try:
        questions = json.loads(text)["questions"]
    except (ValueError, KeyError, TypeError):
        return None
    return questions if isinstance(questions, list) and len(questions) == EACH and all(isinstance(q, str) for q in questions) else None


def ask(rule, tries=6):
    body = {"model": MODEL, "thinking": {"type": "disabled"}, "response_format": {"type": "json_object"}, "max_tokens": 600,
            "messages": [{"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": shown_to_writer(rule)}]}
    request = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["DEEPSEEK_API_KEY"]})
    for n in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=90) as reply:
                got = json.load(reply)
            questions = read_reply(got["choices"][0]["message"]["content"])
            if questions:
                return {"id": rule["id"], "stamp": stamp(rule), "questions": questions, "model": got["model"], "usage": got["usage"]}
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise SystemExit(f"DeepSeek refused: {e.code}")      # a wrong key or an empty account: trying again does not help
        except (OSError, ValueError):       # the line dropped, or half a reply came
            pass
        time.sleep(min(60, 2 ** n))
    return None


def cost(rows):
    use = Counter()
    for r in rows:
        again = r["usage"].get("prompt_cache_hit_tokens", 0)
        use.update({"in": r["usage"]["prompt_tokens"] - again, "again": again, "out": r["usage"]["completion_tokens"]})
    return sum(use[k] * PRICE[k] for k in PRICE) / 1e6


def written(rules):
    """{rule: its row}, only those written from the rule as it is now and with the instructions as they are now."""
    path, now = OUT / "raw.jsonl", {r["id"]: stamp(r) for r in rules}
    rows = map(json.loads, path.read_text(encoding="utf-8").splitlines()) if path.exists() else ()
    return {r["id"]: r for r in rows if now.get(r["id"]) == r["stamp"]}


def make(when=None):
    double = dear(datetime.now(timezone.utc))
    if double and when != "now":
        sys.exit("DeepSeek costs double now. Wait until 11:00 in Nigeria (weekday mornings from 07:00 are dear, and 02:00 to 05:00), or use: make now")
    rules = shown_rules()
    done, lock = written(rules), threading.Lock()
    todo = [r for r in rules if r["id"] not in done]
    print(len(rules), "rules,", len(todo), "to write", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "raw.jsonl", "a", encoding="utf-8", newline="\n") as f, ThreadPoolExecutor(AT_ONCE) as pool:
        def one(rule):
            row = ask(rule)
            if row:
                with lock:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    f.flush()
        jobs = [pool.submit(one, r) for r in todo]
        for n, job in enumerate(jobs, 1):
            try:
                job.result()
            except SystemExit:
                pool.shutdown(wait=False, cancel_futures=True)
                raise
            if n % 200 == 0:
                print(n, "done", flush=True)
    done = written(rules)
    print(f"{len(done)} of {len(rules)} rules written, about ${cost(done.values()):.2f} at the low price{' (double that for what was written now)' if double else ''}, by", dict(Counter(r["model"] for r in done.values())))
    if len(done) < len(rules):
        print("Some are missing: run this again.")


def sift(questions, rule):
    """The good ones, and the reasons for those thrown out."""
    good, out, seen, known = [], [], set(), numbers(searched_text(rule))
    for q in questions:
        key = " ".join(words(q))
        why = "empty" if not key else "a repeat" if key in seen else "a number that is not in the rule" if numbers(q) - known else None
        seen.add(key)
        out.append(why) if why else good.append(" ".join(q.split()))
    return good, out


def check():
    rules = shown_rules()
    rows, thrown, kept = written(rules), Counter(), []
    if len(rows) < len(rules):
        sys.exit(f"Only {len(rows)} of {len(rules)} rules are written. Run make again.")
    for r in rules:
        good, out = sift(rows[r["id"]]["questions"], r)
        thrown.update(out)
        kept.append({"id": r["id"], "stamp": stamp(r), "questions": good})
    (OUT / "phrasings.jsonl").write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in kept), encoding="utf-8", newline="\n")
    print(sum(len(k["questions"]) for k in kept), "phrasings kept; thrown out:", dict(thrown), "; rules left with fewer than 3:", sum(len(k["questions"]) < 3 for k in kept))
    by, everything = {r["id"]: r for r in rules}, [(k["id"], q) for k in kept for q in k["questions"]]
    for n, (i, q) in enumerate(random.Random(SEED).sample(everything, SAMPLE), 1):
        print(f"\n{n}. {q}\n{shown_to_writer(by[i])}")


def read_phrasings(rules):
    """[the phrasings of each rule], in the order of the rules. Stops if a rule has changed since."""
    kept = {k["id"]: k for k in map(json.loads, (OUT / "phrasings.jsonl").read_text(encoding="utf-8").splitlines())}
    if any(r["id"] not in kept or kept[r["id"]]["stamp"] != stamp(r) for r in rules):
        sys.exit("A rule or the instructions changed after the phrasings were written: run make and check again.")
    return [kept[r["id"]]["questions"] for r in rules]


def best_of(own, extra, owner):
    """own: how near the question is to each rule; extra: to each phrasing, belonging to rule owner[n]. A rule counts by the nearest of them all."""
    out = np.array(own, copy=True)
    np.maximum.at(out, owner, extra)
    return out


def order(by_word, near):
    """Rule numbers, best first, merged as src/search.py does it."""
    return merge(by_word, np.argsort(-near, kind="stable")[:DEPTH].tolist(), weights=WEIGHTS)


def share(found, needed, n):
    return float(np.mean([set(need) <= set(f[:n]) for f, need in zip(found, needed, strict=True)]))


def choose(gains):
    """The settings that add enough in the first look, or none."""
    return [s for s in SETTINGS if gains[s] >= ENOUGH - 1e-9]


def look(run="search-2"):
    folder, rules = ROOT / "runs" / run, shown_rules()
    rows = [json.loads(line) for line in (folder / "questions.jsonl").read_text(encoding="utf-8").splitlines()]
    then = [json.loads(line) for line in (folder / "rules.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(r["id"], r["text"]) for r in then] == [(c["id"], searched_text(c)) for c in rules], "the rules have changed since the search was scored"
    phrasings, texts = read_phrasings(rules), [r["text"] for r in then]
    owner = np.array([n for n, some in enumerate(phrasings) for _ in some])
    plain, joined = WordSearch(texts), WordSearch([" ".join([t, *some]) for t, some in zip(texts, phrasings)])
    words_alone, words_more = ([w.ranked(q["text"]) for q in rows] for w in (plain, joined))
    embed, z = Embedder(PLAIN_MODEL, threads=4), np.load(folder / "vectors-hard.npz")
    keep = lambda some, label: cached_vectors(some, embed, PROCESSED / "vectors", label)
    own = keep(texts, "rules")
    more = keep([ASK + q for some in phrasings for q in some], "phrasings")      # read as questions, like those they are compared with
    asked_texts = sorted({ASK + q["text"] for q in rows})
    first = dict(zip(asked_texts, keep(asked_texts, "questions")))
    parts, place, found = {k: z[k].astype(np.float32) for k in z.files}, Counter(), {}
    ids, needed = [r["id"] for r in then], [q["needed"] for q in rows]
    for n, q in enumerate(rows):
        k = q["part"]
        trained = parts[f"rules_{k}"] @ parts[f"questions_{k}"][place[k]]
        place[k] += 1
        v = first[ASK + q["text"]]
        far, near = own @ v, best_of(own @ v, more @ v, owner)
        for label, by_word, scores in (("trained, without", words_alone, trained), ("trained, words", words_more, trained), ("untrained, without", words_alone, far),
                                       ("untrained, words", words_more, far), ("untrained, meaning", words_alone, near), ("untrained, both", words_more, near)):
            found.setdefault(label, []).append([ids[i] for i in order(by_word[n], scores)])
    report = {label: {n: share(f, needed, n) for n in (5, 8, READ, 50)} for label, f in found.items()}
    for label, by in report.items():
        print(f"{label:<22}" + "  ".join(f"{n}: {x:6.1%}" for n, x in by.items()))
    gains = {"words": report["trained, words"][READ] - report["trained, without"][READ], **{s: report[f"untrained, {s}"][READ] - report["untrained, without"][READ] for s in ("meaning", "both")}}
    print(f"\nAdded among the first {READ}, search alone:", {s: f"{100 * g:+.1f} points" for s, g in gains.items()})
    print("Goes on to the full run:", ", ".join(choose(gains)) or "nothing. The idea is dropped here.")
    (OUT / "look.json").write_text(json.dumps({"run": run, "questions": len(rows), "shares": report, "gains": gains,
                                               "phrasings_sha256": hashlib.sha256((OUT / "phrasings.jsonl").read_bytes()).hexdigest()}, indent=1), encoding="utf-8")


def rehearse():
    for rule in INVENTED:
        row = ask(rule)
        print(row and row["model"], row and row["usage"], *(row["questions"] if row else ["no usable reply"]), sep="\n  ")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    steps = {"try": rehearse, "make": make, "check": check, "look": look}
    if sys.argv[1:] not in ([s] for s in steps) and sys.argv[1:] != ["make", "now"]:
        sys.exit(__doc__)
    steps[sys.argv[1]](*sys.argv[2:])
