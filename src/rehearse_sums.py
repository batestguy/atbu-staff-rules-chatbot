"""The rehearsal for sums done by code, on invented rules: does the real training notebook hide the results, stop at "=", add the result and go on?

    .venv\\Scripts\\python.exe src\\rehearse_sums.py make
    .venv\\Scripts\\python.exe src\\prepare_run.py rehearsal 2B 3407
    then, in WSL:  notebooks/run_alone_on_colab.sh train rehearsal-2B-3407
    .venv\\Scripts\\python.exe src\\rehearse_sums.py score rehearsal-2B-3407

20 examples with a sum and 4 with a number and none, learned by heart (about 300 steps). Afterwards they are asked again, and the same 24 once more with
other numbers. **None of the rules is real.** The limits are in docs/PLAN.md, 2027-01-02, and were fixed before the run.
"""
import json
import re
import sys

from check_questions import ROOT
from sum_tokens import sources
from sums import SUM, Unreadable, settle, work_out

FOLDER = ROOT / "data" / "processed" / "rehearse_sums"
READER = "You explain staff rules in plain English. Use only the rules you are given. Name the section you used. If the rules given do not answer the question, say so and do not guess."
so = lambda two, *good: "yes" if work_out(two) in good else "no"
less, more, early, late = "less than", "more than", "earlier than", "later than"

# (rule, question, answer, values to learn, other values). Between « and » stands a sum; code adds the result.
MADE = [
    ("Section 5.1 Canoes. A canoe permit lasts 4 weeks from the day it is issued.", lambda d: f"My canoe permit was issued on {d}. Until when is it good?",
     lambda d: f"A permit lasts 4 weeks. Four weeks from {d} is «{d} + 4 weeks» (section 5.1).", ("6 March",), ("11 July",)),
    ("Section 5.2 Lanterns. Ask for a lantern at least 3 months before the festival.", lambda d: f"The festival is on {d}. By when must I ask for a lantern?",
     lambda d: f"Ask at least 3 months before. Three months before {d} is «{d} - 3 months» (section 5.2).", ("19 October",), ("8 June",)),
    ("Section 6.1 Bell Warden. The Bell Warden serves for 2 years from the day of appointment.", lambda d: f"I became Bell Warden on {d}. What is my last day?",
     lambda d: f"You serve for 2 years. From {d} that ends on «{d} for 2 years» (section 6.1).", ("1 May 2026",), ("1 September 2025",)),
    ("Section 6.2 Lighthouse. A keeper who is away for more than 12 days loses the post.", lambda a, b: f"I left the lighthouse on {a} and was away until {b}. Do I lose the post?",
     lambda a, b: f"The limit is 12 days. From {a} to {b} is «{a} to {b}», which is «{work_out(f'{a} to {b}')} vs 12 days» 12 days, so {so(f'{a} to {b} vs 12 days', more)} (section 6.2).", ("3 April", "20 April"), ("7 August", "15 August")),
    ("Section 7.1 Kites. A kite flyer needs at least 18 months of practice before a contest.", lambda a, b: f"I began to practise in {a}. Can I fly in the contest of {b}?",
     lambda a, b: f"You need at least 18 months. From {a} to {b} is «{a} to {b} in months», which is «{work_out(f'{a} to {b} in months')} vs 18 months» 18 months, so {so(f'{a} to {b} in months vs 18 months', more)} (section 7.1).", ("March 2024", "December 2025"), ("May 2025", "July 2026")),
    ("Section 7.2 Drums. Nobody may play in the parade who came to fewer than 75% of the lessons.", lambda n, x: f"There were {n} drum lessons and I came to {x}. May I play in the parade?",
     lambda n, x: f"You need 75% of the lessons. 75% of {n} is «75% of {n}», and {x} is «{x} vs {work_out(f'75% of {n}')}» that, so {so(f'{x} vs 75% of {n}', more)} (section 7.2).", (40, 27), (32, 29)),
    ("Section 8.1 Choir. A new song needs a majority of the choir.", lambda n, x: f"The choir has {n} singers and {x} want the new song. Is that enough?",
     lambda n, x: f"A song needs a majority. The majority of {n} is «majority of {n}», and {x} is «{x} vs {work_out(f'majority of {n}')}» that, so {so(f'{x} vs majority of {n}', more)} (section 8.1).", (38, 25), (54, 21)),
    ("Section 8.2 Ferry. A passenger pays the fare and the deposit together.", lambda a, b: f"My fare is {a} and the deposit is {b}. What do I pay?",
     lambda a, b: f"You pay both together: «{a} + {b}» (section 8.2).", ("N640", "N1,250"), ("N980", "N2,300")),
    ("Section 9.1 Boats. A boat loan is paid back in 8 equal parts.", lambda a: f"I borrowed {a} for a boat. How much is each part?",
     lambda a: f"The loan is paid back in 8 equal parts. {a} over 8 is «{a} / 8» each (section 9.1).", ("N56,000",), ("N72,000",)),
    ("Section 9.2 Rest. Harbour staff earn 3 rest days for each month of work.", lambda m: f"I worked {m} months in the harbour. How many rest days have I earned?",
     lambda m: f"You earn 3 days a month. {m} months at 3 days is «{m} x 3» days (section 9.2).", (7,), (11,)),
    ("Section 10.1 Kite leave. Everyone has 23 days of kite leave a year.", lambda x: f"I have used {x} days of my kite leave. How many are left?",
     lambda x: f"You have 23 days a year. 23 minus {x} is «23 - {x}», so that many days are left (section 10.1).", (9,), (14,)),
    ("Section 10.2 Ladders. A ladder pass runs out after 48 months.", lambda d: f"I got my ladder pass in {d}. When does it run out?",
     lambda d: f"It runs out after 48 months, which is «48 months in years». From {d} that is «{d} + 4 years» (section 10.2).", ("May 2024",), ("November 2025",)),
    ("Section 11.1 Council of Gulls. The quorum is 50 or one quarter of the members, whichever is smaller.", lambda n: f"The Council of Gulls has {n} members. What is the quorum?",
     lambda n: f"One quarter of {n} is «1/4 of {n}». The smaller of 50 and {work_out(f'1/4 of {n}')} is «smaller of 50 and {work_out(f'1/4 of {n}')}», so that is the quorum (section 11.1).", (120,), (280,)),
    ("Section 11.2 Net loans. All loans together may take at most one third of a month's pay.", lambda p, a, b: f"I earn {p} a month and pay back {a}. May I add a net loan of {b} a month?",
     lambda p, a, b: f"The most is one third of your pay: «1/3 of {p}». Together you would pay «{a} + {b}», which is «{work_out(f'{a} + {b}')} vs {work_out(f'1/3 of {p}')}» that, so {so(f'{a} + {b} vs 1/3 of {p}', less)} (section 11.2).", ("N90,000", "N12,000", "N25,000"), ("N150,000", "N18,000", "N22,000")),
    ("Section 12.1 Whistles. A lost whistle must be reported within 45 days.", lambda d, x: f"I lost my whistle on {d}. Is {x} in time to report it?",
     lambda d, x: f"You have 45 days. 45 days from {d} is «{d} + 45 days», and {x} is «{x} vs {work_out(f'{d} + 45 days')}» that, so {so(f'{x} vs {d} + 45 days', early)} (section 12.1).", ("4 May", "10 June"), ("2 September", "9 November")),
    ("Section 12.2 Cooks. A ship's cook needs at least 6 years at sea.", lambda x: f"I have been at sea for {x} years. Can I be a ship's cook?",
     lambda x: f"You need at least 6 years, so you are «6 years - {x} years» short. So no (section 12.2).", (2,), (3,)),
    ("Section 13.1 Broken oars. Whoever breaks an oar pays half of its price.", lambda a: f"I broke an oar that cost {a}. What must I pay?",
     lambda a: f"You pay half of the price: «1/2 of {a}» (section 13.1).", ("N8,400",), ("N13,600",)),
    ("Section 13.2 Old boats. A boat of more than 15 years may not leave the harbour.", lambda a, b: f"My boat was built in {a}. May it leave the harbour in {b}?",
     lambda a, b: f"A boat of more than 15 years may not leave. From {a} to {b} is «{b} - {a}» years, which is «{work_out(f'{b} - {a}')} vs 15» 15, so {so(f'{b} - {a} vs 15', less)} (section 13.2).", (2007, 2026), (2016, 2028)),
    ("Section 14.1 Roof garden. New staff may plant once 7 weeks have passed since they joined.", lambda d, x: f"I joined on {d}. May I plant on {x}?",
     lambda d, x: f"You may plant after 7 weeks. Seven weeks from {d} is «{d} + 7 weeks», and {x} is «{x} vs {work_out(f'{d} + 7 weeks')}» that, so {so(f'{x} vs {d} + 7 weeks', late)} (section 14.1).", ("12 March", "9 May"), ("3 June", "1 July")),
    ("Section 14.2 Timekeeper. The Timekeeper serves for 3 years and may be renewed once for 3 years.", lambda d: f"I became Timekeeper on {d}. If I am renewed, when do I finish?",
     lambda d: f"With one renewal it is «3 years + 3 years». From {d} that ends on «{d} for 6 years» (section 14.2).", ("1 April 2025",), ("1 October 2026",)),
    # a number, and no sum
    ("Section 14.1 Roof garden. New staff may plant once 7 weeks have passed since they joined. The Head Gardener may agree to less.", lambda d: f"I joined on {d}. Who can let me plant sooner?",
     lambda d: "The Head Gardener may agree to less than 7 weeks (section 14.1).", ("4 May",), ("21 August",)),
    ("Section 15.1 Umbrellas. An umbrella is lent for 12 days. The deposit is N75.", lambda d: f"I borrowed an umbrella on {d}. How much is the deposit?",
     lambda d: "The deposit is N75 (section 15.1).", ("6 June",), ("17 March",)),
    ("Section 15.2 Clocks. The Deputy Timekeeper winds the clocks every 8 days.", lambda x: f"I have worked here for {x} years. Who winds the clocks?",
     lambda x: "The Deputy Timekeeper winds them, every 8 days (section 15.2).", (11,), (19,)),
    ("Section 16.1 Night bakery. Each person may take 3 loaves. The bakery opens at 10 in the evening.", lambda x: f"There are {x} of us in the crew. How many loaves may one person take?",
     lambda x: "Each person may take 3 loaves (section 16.1).", (17,), (26,)),
]
SUMS, NONE = 20, 4


def conversation(rule, question, answer, values):
    said = re.sub("«([^»]+)»", lambda m: f"{{{m[1]} = {work_out(m[1])}}}", answer(*values))
    chat = [{"role": "system", "content": READER}, {"role": "user", "content": f"RULES (invented)\n\n{rule}\n\nQUESTION: {question(*values)}"}, {"role": "assistant", "content": said}]
    settle(said, sources(chat))
    return {"messages": chat}


def make():
    learned = [conversation(r, q, a, first) for r, q, a, first, _ in MADE]
    other = [conversation(r, q, a, second) for r, q, a, _, second in MADE]
    FOLDER.mkdir(exist_ok=True)
    for name, rows in (("reader_train", learned), ("reader_practice", learned + other)):
        (FOLDER / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
        print(name, len(rows), "with", sum(len(SUM.findall(r["messages"][-1]["content"])) for r in rows), "sums")


def judged(answers, chats):
    """For the 24 learned and the 24 with other numbers: word for word right, and whether every sum was stopped at, filled in and gone on from."""
    flat, out = lambda t: " ".join(t.split()), []
    for a, c in zip(answers, chats, strict=True):
        wanted, given = c["messages"][-1]["content"], sources(c["messages"])
        try:
            sound = "refused" not in a and settle(a["raw"], given)[0] == a["got"]
        except Unreadable:
            sound = False
        n = len(SUM.findall(a["raw"]))
        out.append({"right": flat(a["raw"]) == flat(wanted), "sound": sound, "sums": n, "wanted": len(SUM.findall(wanted)),
                    "same sums": [flat(m[1]) for m in SUM.finditer(a["raw"])] == [flat(m[1]) for m in SUM.finditer(wanted)]})
    return out[:len(MADE)], out[len(MADE):]


def passes(full, small):
    """The limits fixed in the plan. full, small: judged() for the learned examples, from the full model and from the compact one."""
    return (all(r["right"] and r["sound"] for r in full) and all(r["sound"] and (r["sums"] > 0) == (r["wanted"] > 0) for r in small)
            and sum(r["right"] for r in small[:SUMS]) >= 19)


def score(run):
    out, chats, got = ROOT / "runs" / run, [json.loads(x) for x in (ROOT / "runs" / run / "practice.jsonl").read_text(encoding="utf-8").splitlines()], {}
    print("tokens:", json.loads((out / "encoding.json").read_text(encoding="utf-8")))
    for name in ("practice_answers", "compact_answers"):
        answers = json.loads((out / f"{name}.json").read_text(encoding="utf-8"))
        got[name], other = judged(answers, chats)
        for label, rows in (("learned", got[name]), ("other numbers", other)):
            print(f"{name}, {label}: word for word {sum(r['right'] for r in rows[:SUMS])} of {SUMS} with a sum and {sum(r['right'] for r in rows[SUMS:])} of {NONE} without;",
                  f"the same sums {sum(r['same sums'] for r in rows[:SUMS])} of {SUMS}; every sum done and gone on from {sum(r['sound'] for r in rows)} of {len(rows)}")
        for a, c, r in zip(answers, chats, got[name] + other):
            if not r["right"]:
                print("  WANTED", c["messages"][-1]["content"], "\n  GOT   ", a["raw"], f"| refused: {a['refused']}" if "refused" in a else "")
    print("\nTHE REHEARSAL PASSES" if passes(got["practice_answers"], got["compact_answers"]) else "\nTHE REHEARSAL DOES NOT PASS")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["make"]:
        make()
    elif len(sys.argv) == 3 and sys.argv[1] == "score":
        score(sys.argv[2])
    else:
        sys.exit(__doc__)
