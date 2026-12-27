"""Have two AI judges check the second test (the six other documents), then lock it.

    .venv\\Scripts\\python.exe src\\judge_questions.py --make 1     # sheets for round 1: two for judge a, two for judge b
    .venv\\Scripts\\python.exe src\\judge_questions.py --mark 1     # after the judges have written their answers
    .venv\\Scripts\\python.exe src\\judge_questions.py --lock

Everything is in eval/private/second/ (never in git). planted.jsonl holds spoiled copies of the questions: {"of": id, "judge": "a" or "b",
"what": the mistake, "question": the spoiled record}. A sheet never holds a question together with its own spoiled copy, so each judge's
two sheets go to two fresh agents. A judge who catches under 95% of the spoiled copies is thrown out and the round recorded as failed.
A question is passed only when both judges passed its present wording. The rest are rewritten and go into the next round, among enough
passed ones to hide the spoiled copies. Locking writes eval/test_lock_2.json, which is public: checksums and counts only.
The final run must call verify_second() first: it also stops if a rule that a question rests on has changed since the lock.
"""
import datetime
import hashlib
import json
import random
import re
import sys
from collections import Counter

from check_questions import ROOT, TESTS, load, problems
from lock_questions import checksums, verify
from prompts import name
from question_page import mark_of

FOLDER, COUNTS = TESTS["second"]
LOCK = ROOT / "eval" / "test_lock_2.json"
JUDGES = "ab"
PASS = 0.95
FEWEST = 15         # with fewer spoiled copies than this, a judge's score says little
AMONG = 25          # passed questions shown again in a short round
PLANT = 20          # spoiled copies in a short round; new agents judge it, so any of them will do


def says(text, fact):
    """Is one of the accepted forms of the fact ('6|six') in the text, as whole words? 'No' is not in 'know'. A hyphen, a dash and a
    space count as the same, and so do straight and curly apostrophes."""
    def plain(s):
        return " ".join(re.sub(r"[-\u2010-\u2015\u2212]", " ", s.replace("\u2019", "'")).split())
    return any(re.search(r"(?<!\w)" + re.escape(plain(form)) + r"(?!\w)", plain(text), re.IGNORECASE) for form in fact.split("|"))


def unfair(questions):
    return [f"{q['id']}: its own answer does not say required fact {n}" for q in questions for n, fact in enumerate(q["key_facts"], 1)
            if not says(" ".join(q["answers"]), fact)]


def text_of(q, number, clauses):
    """One question as the judge sees it. Its id is left out, so that a spoiled copy cannot be told by it."""
    talk = "\n".join(f"  STAFF: {a}\n  ANSWER: {b}" for a, b in zip(q["questions"], q["answers"]))
    if q["type"] == "not_covered":
        rules = "  THE WRITER SAYS: none of the eight documents answers this. Searched for: " + ", ".join(q["searched"])
    else:
        rules = "\n".join(f"  RULE {i} ({name(clauses[i])}; {clauses[i]['section_title']})\n"
                          + (f"    under: {' '.join(clauses[i]['lead_in'].split())}\n" if clauses[i]["lead_in"] else "")
                          + f"    {' '.join(clauses[i]['text'].split())}" for i in q["clauses"])
        rules += f"\n  MUST BE IN A RIGHT ANSWER: {'; '.join(q['key_facts'])}"
        if q["worked_out"]:
            rules += f"\n  WORKED OUT BY THE WRITER: {'; '.join(q['worked_out'])}"
        if q.get("also"):
            rules += f"\n  THE WRITER SAYS THESE RULES SAY THE SAME: {', '.join(q['also'])}"
    return f"ITEM {number}\n{talk}\n{rules}\n"


def sheets(questions, planted, clauses, passed, judge, turn):
    """Return [(sheet, key)]: two halves for a full round, one short sheet when most questions have passed already."""
    rng = random.Random(f"{judge}{turn}")
    spoiled = {p["of"]: p for p in planted if p["judge"] == judge}
    left = [q for q in questions if q["id"] not in passed]
    if len(left) > len(questions) / 2:
        order = rng.sample(questions, len(questions))
        order.sort(key=lambda q: (q["id"] in spoiled, q["type"]))
        halves = [order[::2], order[1::2]]
        parts = [(half, [spoiled[q["id"]] for q in other if q["id"] in spoiled]) for half, other in (halves, halves[::-1])]
    else:
        usable = [p for p in planted if p["of"] in passed]             # one still being changed could give its spoiled copy away
        usable = rng.sample(usable, min(PLANT, len(usable)))
        spare = [q for q in questions if q["id"] in passed and q["id"] not in {p["of"] for p in usable}]
        parts = [(left + rng.sample(spare, min(AMONG, len(spare))), usable)]
    out = []
    for real, wrong in parts:
        items = [(q, {"id": q["id"], "mark": mark_of(q, clauses)}) for q in real] + [(p["question"], {"of": p["of"], "planted": p["what"]}) for p in wrong]
        rng.shuffle(items)
        out.append(("\n".join(text_of(q, n, clauses) for n, (q, _) in enumerate(items, 1)), {str(n): k for n, (_, k) in enumerate(items, 1)}))
    return out


def score(keys, answers):
    """One judge's sheets together. Return (planted caught, planted, {id: mark of a passed question}, {id: why it is wrong})."""
    caught, planted, passed, wrong = [], [], {}, {}
    for key, said in zip(keys, answers, strict=True):
        if set(key) != set(said) or any(a["verdict"] not in ("right", "wrong") for a in said.values()):
            raise ValueError(f"every item needs one verdict, right or wrong; look at {sorted(set(key) ^ set(said), key=int)}")
        for n, k in key.items():
            is_wrong = said[n]["verdict"] == "wrong"
            if "planted" in k:
                planted.append(k)
                caught += [k] * is_wrong
            elif is_wrong:
                wrong[k["id"]] = said[n].get("why", "")
            else:
                passed[k["id"]] = k["mark"]
    return caught, planted, passed, wrong


def good_judge(caught, planted):
    return len(planted) >= FEWEST and len(caught) >= PASS * len(planted)


def record(judged, judge, passed, wrong):
    """The latest word of a judge counts: a question called wrong loses that judge's earlier pass."""
    kept = {i: m for i, m in judged.get(judge, {}).items() if i not in wrong}
    return {**judged, judge: {**kept, **passed}}


def passed_by_both(questions, clauses, judged):
    return {q["id"] for q in questions if all(judged.get(j, {}).get(q["id"]) == mark_of(q, clauses) for j in JUDGES)}


def rules_checksum(questions, clauses):
    """Changes when a question, its answer or the wording of a rule it rests on changes, the rules in 'also' included."""
    seen = [[mark_of(q, clauses), *([clauses[i]["lead_in"], clauses[i]["text"]] for i in q.get("also", []))] for q in questions]
    return hashlib.sha256(json.dumps(seen, ensure_ascii=False).encode("utf-8")).hexdigest()


def verify_second():
    verify(LOCK, FOLDER)
    questions, clauses, _ = load("second")
    if json.loads(LOCK.read_text(encoding="utf-8"))["questions_and_rules_sha256"] != rules_checksum(questions, clauses):
        raise ValueError("a rule that the second test rests on has changed since it was locked")


def read(path, otherwise):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else otherwise


def write(path, what):
    path.write_text(json.dumps(what, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main():
    if LOCK.exists():
        sys.exit("The second test is already locked. Nothing changed.")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    questions, clauses, held_out = load("second")
    folder, judged_at = FOLDER / "judge", FOLDER / "judged.json"
    judged = read(judged_at, {"rounds": []})
    found, passed = problems(questions, clauses, held_out, COUNTS) + unfair(questions), passed_by_both(questions, clauses, judged)
    if found:
        sys.exit("Fix these first.\n" + "\n".join(found))
    if sys.argv[1] == "--lock":
        if len(passed) < len(questions):
            sys.exit(f"Not locked: {len(questions) - len(passed)} questions have not been passed by both judges.")
        write(LOCK, {"locked_on": datetime.date.today().isoformat(), "sha256": checksums(FOLDER),
                     "questions_and_rules_sha256": rules_checksum(questions, clauses), "checked_by_person": 0,
                     "checked_by_two_ai_judges": len(passed), "judging_rounds": judged["rounds"],
                     "questions": dict(Counter(q["type"] for q in questions))})
        verify_second()
        sys.exit(f"Locked {len(questions)} questions. Commit {LOCK.relative_to(ROOT)}.")
    turn = int(sys.argv[2])
    folder.mkdir(exist_ok=True)
    if any(r["round"] == turn for r in judged["rounds"]) or sys.argv[1] == "--make" and list(folder.glob(f"r{turn}_*_answers.json")):
        sys.exit(f"Round {turn} has been judged already. Nothing changed.")
    if sys.argv[1] == "--make":
        for old in (ROOT / ".tmp").glob(f"judge_key_r{turn}_*.json"):
            old.unlink()
        planted = [json.loads(line) for line in (FOLDER / "planted.jsonl").read_text(encoding="utf-8").splitlines()]
        for j in JUDGES:
            for n, (sheet, key) in enumerate(sheets(questions, planted, clauses, passed, j, turn), 1):
                (folder / f"r{turn}_{j}{n}.txt").write_text(sheet, encoding="utf-8", newline="\n")
                write(ROOT / ".tmp" / f"judge_key_r{turn}_{j}{n}.json", key)
                print(f"r{turn}_{j}{n}.txt: {len(key)} items, {sum('planted' in k for k in key.values())} of them planted")
        return
    for j in JUDGES:
        keys = [read(p, None) for p in sorted((ROOT / ".tmp").glob(f"judge_key_r{turn}_{j}*.json"))]
        said = [read(folder / f"r{turn}_{j}{n}_answers.json", None) for n in range(1, len(keys) + 1)]
        caught, planted, right, wrong = score(keys, said)
        good = good_judge(caught, planted)
        judged["rounds"].append({"round": turn, "judge": j, "caught": len(caught), "planted": len(planted), "counted": good})
        print(f"judge {j}: caught {len(caught)} of {len(planted)}; {len(right)} right, {len(wrong)} wrong" + ("" if good else " - THROWN OUT"))
        if good:
            judged = record(judged, j, right, wrong)
            write(folder / f"r{turn}_{j}_wrong.json", wrong)
    write(judged_at, judged)
    left = [q["id"] for q in questions if q["id"] not in passed_by_both(questions, clauses, judged)]
    print(f"{len(questions) - len(left)} passed by both judges; still to settle: {left}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
