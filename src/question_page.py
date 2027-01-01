"""Make the page on which the owner checks the drafted test questions: eval/private/questions.html (never in git).

    .venv\\Scripts\\python.exe src\\question_page.py

Stops if src/check_questions.py finds a problem, so the owner never checks a draft with a known mistake.
Leaves out questions whose present wording the owner has already checked (src/lock_questions.py records that).
Also leaves out those the AI judge passed and the owner was not asked to check (eval/private/judged.json).
"""
import hashlib
import html
import json
import re
import sys

from check_questions import PRIVATE, load, problems
from prompts import name
from review_page import highlight

TITLES = {"fact": "Plain facts", "situation": "Real-life situations", "follow_up": "Conversations",
          "held_out": "Topics kept out of training", "not_covered": "Not covered by the rules"}
BOOK = {"senior": "Senior staff rules", "junior": "Junior staff rules"}

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Check the test questions</title><style>
body{font:17px/1.5 system-ui,sans-serif;margin:0;color:#111;background:#fff}
header{position:sticky;top:0;background:#fff;border-bottom:2px solid #333;padding:.6rem 1rem;z-index:1}
h1{font-size:1.2rem;margin:0 0 .3rem}button,select{font:inherit;padding:.3rem .7rem}main{padding:1rem}
.q{display:grid;grid-template-columns:1fr 1fr;gap:1.5rem;border-bottom:3px solid #333;padding:1rem 0;scroll-margin-top:7rem}
h2{font-size:1rem;margin:0 0 .4rem}h3{font-size:1rem;margin:.2rem 0}p{margin:.2rem 0 .6rem}.a{border-left:4px solid #0b57d0;padding-left:.7rem}
pre{white-space:pre-wrap;font:inherit;font-size:.95rem;margin:.2rem 0 .8rem;border:1px solid #767676;border-radius:6px;padding:.6rem;max-height:22rem;overflow:auto}
mark{background:#ffe08a;color:#111;font-weight:600}fieldset{border:0;padding:0;margin:.6rem 0}label{margin-right:1rem}
input[type=text]{font:inherit;width:95%}:focus-visible{outline:3px solid #0b57d0;outline-offset:2px}
@media(max-width:800px){.q{grid-template-columns:1fr}header{position:static}}
</style></head><body><header><h1>Is each answer right, going by the rule beside it?</h1>
<label>Show <select id="show">__OPTIONS__<option value="open" selected>Not marked yet</option></select></label>
<button id="save">Save my checks</button> <span id="count" role="status"></span></header>
<main id="main"></main><script>
const ALL=__DATA__,KEY="atbu-questions-__STAMP__",marks=JSON.parse(localStorage.getItem(KEY)||"{}"),
main=document.getElementById("main"),show=document.getElementById("show"),done=q=>marks[q.id]&&marks[q.id].result;
const esc=s=>s.replace(/&/g,"&amp;").replace(/"/g,"&quot;").replace(/</g,"&lt;");
function count(){const part=ALL.filter(q=>q.type===show.value);
document.getElementById("count").textContent=(part.length?part.filter(done).length+" of "+part.length+" here, ":"")+ALL.filter(done).length+" of "+ALL.length+" in all";}
function draw(){main.innerHTML=ALL.filter(q=>show.value==="open"?!done(q):q.type===show.value).map(q=>{const m=marks[q.id]||{};
return `<section class="q" aria-labelledby="h-${q.id}"><div><h2 id="h-${q.id}">${q.title}</h2>${q.talk}<fieldset><legend>Your check</legend>`+
`<label><input type="radio" name="${q.id}" value="right" ${m.result==="right"?"checked":""}> Correct</label>`+
`<label><input type="radio" name="${q.id}" value="wrong" ${m.result==="wrong"?"checked":""}> Needs a change</label></fieldset>`+
`<label>What should change? <input type="text" data-id="${q.id}" value="${esc(m.note||"")}"></label></div><div>${q.rule}</div></section>`}).join("")||"<p>Nothing left here.</p>";count();}
main.addEventListener("change",e=>{const t=e.target,id=t.dataset.id||t.name;marks[id]=marks[id]||{};
if(t.type==="radio")marks[id].result=t.value;else marks[id].note=t.value;localStorage.setItem(KEY,JSON.stringify(marks));count();});
show.addEventListener("change",draw);document.getElementById("save").addEventListener("click",()=>{const a=document.createElement("a");
a.href=URL.createObjectURL(new Blob([JSON.stringify({stamp:"__STAMP__",marks},null,1)],{type:"application/json"}));a.download="question_checks.json";a.click();});draw();
</script></body></html>"""


def stamp(questions):
    """Changes when any question or answer changes, but not when one is marked as checked."""
    plain = json.dumps([{**q, "checked_by_owner": False} for q in questions], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(plain.encode("utf-8")).hexdigest()[:12]


def mark_of(q, clauses):
    """What a mark is given to: this question, its answer and the clauses it rests on, word for word."""
    seen = [{**q, "checked_by_owner": False}, [[clauses[i]["lead_in"], clauses[i]["text"]] for i in q["clauses"]]]
    return hashlib.sha256(json.dumps(seen, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def is_checked(q, clauses):
    return q["checked_by_owner"] == mark_of(q, clauses)


def flat(text):
    """Join the PDF's broken lines, but start a new line at each numbered item so long rules stay readable."""
    return re.sub(r" (?=\((?:[a-z]|[ivx]+|\d)\) )", "\n", re.sub(r"\s+", " ", text)).strip()


def rule(q, clauses):
    if q["type"] == "not_covered":
        look = re.compile("|".join(r"(?<!\w)" + re.escape(w) for w in q["searched"]), re.I)
        out = [f"<h3>I searched both rule books for: {html.escape(', '.join(q['searched']))}</h3>"]
        hits = []
        for c in clauses.values():
            text = re.sub(r"\s+", " ", c["text"])
            m = look.search(text)
            if m and c["kind"] != "heading":
                piece = text[max(0, m.start() - 150):m.end() + 200]
                hits.append(f"<h3>{BOOK[c['staff_group']]}, {html.escape(c['section'])}, page {c['page_start']}</h3>"
                            f'<pre tabindex="0">… {html.escape(piece)} …</pre>')
        return "".join(out + (["<p>Nearest places:</p>"] + hits if hits else ["<p>Found nowhere.</p>"]))
    out = []
    for i in q["clauses"]:
        c = clauses[i]
        text = c["text"] if c["kind"] == "table" else flat(c["text"])
        # An item in a list means little without the words above it: who it is for, and when it applies.
        above = f"<p><strong>Comes under:</strong> {highlight(flat(c['lead_in']))}</p>" if c["lead_in"] else ""
        place = name(c) if c["staff_group"] == "all" else f"{BOOK[c['staff_group']]}, {c['section']}, page {c['page_start']}"
        out.append(f"<h3>{html.escape(place)}</h3>{above}"
                   f'<pre tabindex="0">{highlight(text)}</pre>')
    return "".join(out)


NOBODY = {"owner_checks": [], "passed": {}}      # no AI judge: the owner checks everything


def judge_only(q, clauses, judged):
    """The AI judge passed this exact wording and the owner was not asked to check it too."""
    return q["id"] not in judged["owner_checks"] and judged["passed"].get(q["id"]) == mark_of(q, clauses)


def read_judged():
    path = PRIVATE / "judged.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else NOBODY


def to_check(questions, clauses, judged):
    return [q for q in questions if not is_checked(q, clauses) and not judge_only(q, clauses, judged)]


def build(questions, clauses, judged=NOBODY):
    left = to_check(questions, clauses, judged)
    who = {"senior": "senior staff", "junior": "junior staff", "both": "all staff", "all": "everyone"}
    shown = [{"id": q["id"], "type": q["type"], "title": f"{TITLES[q['type']]} {q['id'][-2:]} ({who[q['staff_group']]})",
              "talk": "".join(f"<p><strong>Staff:</strong> {html.escape(a)}</p><p class='a'><strong>Answer:</strong> {html.escape(b)}</p>"
                              for a, b in zip(q["questions"], q["answers"])),
              "rule": rule(q, clauses)} for q in left]
    options = "".join(f'<option value="{t}">{title} ({n})</option>'
                      for t, title in TITLES.items() if (n := sum(q["type"] == t for q in left)))
    data = json.dumps(shown, ensure_ascii=False).replace("</", "<\\/")
    return PAGE.replace("__OPTIONS__", options).replace("__STAMP__", stamp(questions)).replace("__DATA__", data)


def main():
    questions, clauses, held_out = load()
    found = problems(questions, clauses, held_out)
    if found:
        sys.exit("\n".join(found))
    out = PRIVATE / "questions.html"
    out.write_text(build(questions, clauses, read_judged()), encoding="utf-8", newline="\n")
    print(f"{out}: {len(to_check(questions, clauses, read_judged()))} questions to check")


if __name__ == "__main__":
    main()
