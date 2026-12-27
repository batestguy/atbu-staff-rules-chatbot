"""Prepare the differences between two readings for a judge who sees the page, with planted mistakes, and mark the judge's work.

    .venv\\Scripts\\python.exe src\\scan_judge.py laws-establishment            # writes for_judge.json, and the key to .tmp/
    .venv\\Scripts\\python.exe src\\scan_judge.py laws-establishment --mark     # reads answers.json, writes judged.json if the judge passes

Each item has the words before and after, and two choices in random order. In a planted item both choices are wrong: the judge has to
read the page to give the printed words. The judge is never told that there are planted items. Pass mark: 95% of them (docs/PLAN.md).
"""
import json
import random
import re
import sys

from check_questions import ROOT
from compare_readings import CONTEXT, SECOND, stream

PLANTED, PASS = 20, 0.95
SWAPS = {"shall": ("may", "should"), "may": ("shall", "must"), "or": ("and", "nor"), "and": ("or", "with"), "any": ("every", "an"),
         "not": ("now", ""), "by": ("for", "of"), "all": ("any", "both"), "before": ("after", "during"), "after": ("before", "from")}


def wrong_choices(word, rng):
    """Two wrong readings of a printed word, or None if it is not a word worth planting on."""
    digits = re.fullmatch(r"(\D*)(\d+)(\D*)", word)
    if digits:
        n = int(digits[2])
        return [f"{digits[1]}{x}{digits[3]}" for x in rng.sample([m for m in (n + 1, n + 2, n + 5, max(0, n - 1)) if m != n], 2)]
    return list(SWAPS[word]) if word in SWAPS else None


def plant(pages, found, rng, n=PLANTED):
    """pages: {page: second reading}. Pick words far from any difference, at least half of them numbers if there are enough."""
    places = []
    for page, text in pages.items():
        near = [(d["start"] - 60, d["end"] + 60) for d in found if d["page"] == page]
        for m in re.finditer(r"\S+", text):
            wrong = wrong_choices(m[0], rng)
            if wrong and not any(a < m.start() < b for a, b in near):
                places.append((bool(re.search(r"\d", m[0])), page, m.start(), m.end(), m[0], wrong))
    rng.shuffle(places)
    numbers, others = [p for p in places if p[0]], [p for p in places if not p[0]]
    chosen = numbers[:n // 2]
    return chosen + others[:n - len(chosen)]


def build(pages, found, seed=3407):
    """Return (items for the judge, key)."""
    rng = random.Random(seed)
    items = [{"page": d["page"], "at": d["start"], "before": d["before"], "after": d["after"], "choices": [d["second"], d["first"]], "n": d["n"]}
             for d in found if not d["slip"]]
    for _, page, s, e, word, wrong in plant(pages, found, rng):
        items.append({"page": page, "at": s, "before": pages[page][max(0, s - CONTEXT):s], "after": pages[page][e:e + CONTEXT],
                      "choices": wrong, "printed": word})
    items.sort(key=lambda i: (i["page"], i["at"]))
    key = {}
    for number, item in enumerate(items, 1):
        key[str(number)] = {"n": item.pop("n", None), "printed": item.pop("printed", None)}
        item.pop("at")
        rng.shuffle(item["choices"])
        item["id"] = number
    return items, key


def mark(key, answers):
    """Return (planted caught, planted, {difference: decision})."""
    missing = sorted(set(key) - set(answers), key=int)
    if missing:
        raise ValueError(f"no answer for {missing}")
    planted = [k for k, v in key.items() if v["printed"]]
    caught = [k for k in planted if stream(answers[k]["right"])[0] == stream(key[k]["printed"])[0]]
    return caught, planted, {str(v["n"]): answers[k] for k, v in key.items() if v["n"]}


def main():
    doc = sys.argv[1]
    folder, secret = SECOND / doc, ROOT / ".tmp" / f"scan_key_{doc}.json"
    if "--mark" in sys.argv:
        caught, planted, judged = mark(json.loads(secret.read_text(encoding="utf-8")), json.loads((folder / "answers.json").read_text(encoding="utf-8")))
        print(f"{doc}: caught {len(caught)} of {len(planted)} planted mistakes; missed items {sorted(set(planted) - set(caught), key=int)}")
        if len(caught) < PASS * len(planted):
            sys.exit("The judge failed, so its marks are not used.")
        (folder / "judged.json").write_text(json.dumps(judged, ensure_ascii=False, indent=1), encoding="utf-8")
        sys.exit()
    found = json.loads((folder / "differences.json").read_text(encoding="utf-8"))
    items, key = build({p.stem: p.read_text(encoding="utf-8") for p in sorted(folder.glob("p*.txt"))}, found)
    (folder / "for_judge.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    secret.write_text(json.dumps(key, ensure_ascii=False), encoding="utf-8")
    print(f"{doc}: {len(items)} items on {len({i['page'] for i in items})} pages")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
