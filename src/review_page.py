"""Make data/processed/review.html: each PDF page beside its clauses, numbers highlighted.

    .venv\\Scripts\\python.exe src\\review_page.py

Open the file in a browser. Marks are kept in that browser; "Save my checks" downloads them as a file.
It contains ATBU text, so it stays on this laptop.
"""
import hashlib
import html
import json
import random
import re
from pathlib import Path

import pymupdf

OUT = Path(__file__).resolve().parent.parent / "data" / "processed"
SAMPLE = 40
WORDS = ("one two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty fifty sixty "
         "seventy eighty ninety hundred thousand million half third quarter twice first second").split()
MONTHS = "January February March April May June July August September October November December".split()
NUMBERS = re.compile(r"(?<![A-Za-z])(₦?N?\d[\d,./]*%?[⁰¹²³⁴⁵⁶⁷⁸⁹]*(?:st|nd|rd|th)?)|\b((?i:" + "|".join(WORDS) + r"))\b|\b("
                     + "|".join(MONTHS) + r")\b")      # months keep their capital: "may" is not May

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Check the staff rules</title><style>
body{font:17px/1.5 system-ui,sans-serif;margin:0;color:#111;background:#fff}
header{position:sticky;top:0;background:#fff;border-bottom:2px solid #333;padding:.6rem 1rem;z-index:1}
h1{font-size:1.2rem;margin:0 0 .3rem}button,select{font:inherit;padding:.3rem .7rem}
main{padding:1rem}.pair{display:grid;grid-template-columns:1fr 1fr;gap:1.5rem;border-bottom:3px solid #333;padding:1rem 0}
h2{grid-column:1/-1;margin:0;font-size:1.1rem}img{width:100%;border:1px solid #767676}
.c{border:1px solid #767676;border-radius:6px;padding:.6rem;margin:0 0 .8rem}h3{font-size:1rem;margin:0}
pre{white-space:pre-wrap;font:inherit;margin:.4rem 0}.t pre{white-space:pre;overflow-x:auto;font:13px/1.5 monospace}
mark{background:#ffe08a;color:#111;font-weight:600}label{margin-right:1rem}input[type=text]{font:inherit;width:95%}
:focus-visible{outline:3px solid #0b57d0;outline-offset:2px}@media(max-width:800px){.pair{grid-template-columns:1fr}}
</style></head><body><header><h1>Check the numbers against the PDF page</h1>
<label>Show <select id="show"><option value="table">Tables first (most likely to have mistakes)</option>
<option value="sample">Random __SAMPLE__ ordinary clauses</option><option value="clause">All ordinary clauses with numbers</option></select></label>
<button id="save">Save my checks</button> <span id="count" role="status"></span></header>
<main id="main"></main><script>
const PAGES=__DATA__,KEY="atbu-review-__STAMP__",marks=JSON.parse(localStorage.getItem(KEY)||"{}"),
main=document.getElementById("main"),show=document.getElementById("show");
const wanted=c=>show.value==="sample"?c.sample:c.kind===show.value;
if(PAGES.flatMap(p=>p.clauses).every(c=>c.kind!=="table"||(marks[c.id]&&marks[c.id].result)))show.value="sample";
function count(){const all=PAGES.flatMap(p=>p.clauses).filter(wanted);
document.getElementById("count").textContent=all.filter(c=>marks[c.id]&&marks[c.id].result).length+" of "+all.length+" checked";}
function draw(){main.innerHTML="";for(const p of PAGES){const list=p.clauses.filter(wanted);if(!list.length)continue;
const d=document.createElement("section");d.className="pair";
d.innerHTML=`<h2>${p.name}, page ${p.page}</h2><img loading="lazy" src="${p.image}" alt="Page ${p.page} of the ${p.name} PDF"><div>`+
list.map(c=>{const m=marks[c.id]||{};return `<div class="c ${c.kind==="table"?"t":""}"><h3>${c.label}</h3><pre ${c.kind==="table"?'tabindex="0" role="region" aria-label="Table text"':""}>${c.html}</pre>`+
`<label><input type="radio" name="${c.id}" value="right" ${m.result==="right"?"checked":""}> Matches</label>`+
`<label><input type="radio" name="${c.id}" value="wrong" ${m.result==="wrong"?"checked":""}> Something is wrong</label>`+
`<label>What is wrong? <input type="text" data-id="${c.id}" value="${(m.note||"").replace(/&/g,"&amp;").replace(/"/g,"&quot;")}"></label></div>`}).join("")+"</div>";main.append(d);}count();}
main.addEventListener("change",e=>{const t=e.target,id=t.dataset.id||t.name;marks[id]=marks[id]||{};
if(t.type==="radio")marks[id].result=t.value;else marks[id].note=t.value;localStorage.setItem(KEY,JSON.stringify(marks));count();});
show.addEventListener("change",draw);document.getElementById("save").addEventListener("click",()=>{const a=document.createElement("a");
a.href=URL.createObjectURL(new Blob([JSON.stringify(marks,null,1)],{type:"application/json"}));a.download="my_checks.json";a.click();});draw();
</script></body></html>"""


def highlight(text):
    out, last = [], 0
    for m in NUMBERS.finditer(text):
        out += [html.escape(text[last:m.start()]), "<mark>", html.escape(m[0]), "</mark>"]
        last = m.end()
    return "".join(out) + html.escape(text[last:])


def stamp(records):
    """Changes when any clause changes, but not when one is marked as checked. The browser files marks under it."""
    plain = "".join(json.dumps({**r, "checked_by_person": False}, ensure_ascii=False) + "\n" for r in records)
    return hashlib.sha256(plain.encode("utf-8")).hexdigest()[:12]


def main():
    records = [json.loads(line) for line in (OUT / "clauses.jsonl").read_text(encoding="utf-8").splitlines()]
    (OUT / "pages").mkdir(exist_ok=True)
    pages = {}
    for r in records:
        if r["kind"] == "heading" or not NUMBERS.search(r["text"]):
            continue
        key = (r["doc_id"], r["page_start"])
        name = {"senior": "Senior staff", "junior": "Junior staff"}[r["staff_group"]]
        page = pages.setdefault(key, {"name": name, "page": key[1], "image": f"pages/{key[0]}-{key[1]}.png",
                                      "clauses": []})
        ends = f" (continues on page {r['page_end']})" if r["page_end"] > r["page_start"] else ""
        label = html.escape(f"{r['section']} {r['section_title']}") + ends
        if r["off_page"]:
            label += " <em>Some text runs off the printed page, so the picture cannot show it. Ask the Registry.</em>"
        page["clauses"].append({"id": html.escape(r["id"], quote=True), "kind": r["kind"], "label": label,
                                "html": highlight(r["text"])})
    ordinary = [c for p in pages.values() for c in p["clauses"] if c["kind"] == "clause"]
    sample = random.Random(1).sample(ordinary, min(SAMPLE, len(ordinary)))      # fixed, so a rerun picks the same ones
    for c in sample:
        c["sample"] = True
    for doc_id in {k[0] for k in pages}:
        with pymupdf.open(OUT.parent / "raw" / f"{doc_id}.pdf") as pdf:
            for _, n in (k for k in pages if k[0] == doc_id):
                pdf[n - 1].get_pixmap(dpi=100).save(OUT / "pages" / f"{doc_id}-{n}.png")
    data = json.dumps(list(pages.values()), ensure_ascii=False).replace("</", "<\\/")
    page = PAGE.replace("__STAMP__", stamp(records)).replace("__SAMPLE__", str(len(sample))).replace("__DATA__", data)
    (OUT / "review.html").write_text(page, encoding="utf-8", newline="\n")
    kinds = [c["kind"] for p in pages.values() for c in p["clauses"]]
    print(f"{OUT / 'review.html'}: {len(pages)} pages, {kinds.count('table')} tables, {kinds.count('clause')} clauses")


if __name__ == "__main__":
    main()
