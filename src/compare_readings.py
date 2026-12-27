"""Compare the two readings of the scanned pages, and put the judge's decisions into the final text. Nothing here goes into git.

    .venv\\Scripts\\python.exe src\\compare_readings.py laws-establishment            # list the differences for the judge
    .venv\\Scripts\\python.exe src\\compare_readings.py laws-establishment --apply    # write the final pages

First reading: scans/<document>/pNN.json, by text recognition. Second: scans_second/<document>/pNN.txt, by an AI looking at the picture.
Differences go to scans_second/<document>/differences.json. The judge, who sees the picture, writes judged.json: {number: {"right": the
printed words, "sure": true or false}}. The final text (final/pNN.txt) is the second reading with those words put in. Words the judge is not
sure of are marked ⟦so⟧, and src/more_clauses.py sets any clause that holds one aside as doubtful.
Words left in doubt can be looked at once more: settled.json holds [[page, the text with its ⟦ ⟧ marks, the printed text], ...].
A slip is settled without the judge: the first reading has letters that make no known word, the second has known words that look nearly the
same, and neither has a digit or a single-letter label. Everything else goes to the judge.
Spaces, line breaks, capitals and most punctuation do not count as differences; decimal points and % do.
"""
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher

from check_questions import ROOT
from read_scans import SCANS, text_of

PROCESSED = ROOT / "data" / "processed"
SECOND = PROCESSED / "scans_second"
NOTE = re.compile(r"\[\?\]|\[(?:no text|unreadable|picture:[^\]]*|continues on the other half)\]")
NEAR = 4            # differences closer than this are shown as one
CONTEXT = 45


def stream(text):
    """The characters that count, and where each stands in the text."""
    out = [(c.lower(), i) for i, c in enumerate(text)
           if (c.isalnum() and c.isascii()) or c == "%" or (c == "." and text[i - 1:i].isdigit() and text[i + 1:i + 2].isdigit())]
    return "".join(c for c, _ in out), [i for _, i in out]


def whole_words(text, a, b):
    """Widen text[a:b] to the words it touches."""
    while a > 0 and not text[a - 1].isspace():
        a -= 1
    while b < len(text) and not text[b].isspace():
        b += 1
    return a, b


def differences(first, second):
    """[(start, end, words in the second reading, words in the first)]. start and end are places in the second reading."""
    a, at_a = stream(second)
    b, at_b = stream(first)
    found = []
    for op, a0, a1, b0, b1 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if found and a0 - found[-1][1] <= NEAR and b0 - found[-1][3] <= NEAR:
            found[-1][1], found[-1][3] = a1, b1
        else:
            found.append([a0, a1, b0, b1])
    out = []
    for a0, a1, b0, b1 in found:
        def span(text, at, lo, hi):
            if hi > lo:
                return whole_words(text, at[lo], at[hi - 1] + 1)
            place = at[lo] if lo < len(at) else len(text)
            return whole_words(text, place, place) if 0 < lo < len(at) and at[lo] - at[lo - 1] == 1 else (place, place)
        s, e = span(second, at_a, a0, a1)
        f, g = span(first, at_b, b0, b1)
        if out and s <= out[-1][1]:                    # the same word was touched twice
            s0, e0, _, _, f0, g0 = out.pop()
            s, e, f, g = min(s, s0), max(e, e0), min(f, f0), max(g, g0)
        out.append((s, e, second[s:e], first[f:g], f, g))
    moved = {stream(x[2])[0] for x in out if len(x[2]) > 6} & {stream(x[3])[0] for x in out if len(x[3]) > 6}
    return [x[:4] for x in out if stream(x[2])[0] != stream(x[3])[0]
            and not (not x[2].strip() and stream(x[3])[0] in moved) and not (not x[3].strip() and stream(x[2])[0] in moved)]


def vocabulary():
    """Words seen at least twice in the documents that hold real text."""
    texts = [json.loads(line)["text"] for path in [PROCESSED / "clauses.jsonl", *sorted((PROCESSED / "more").glob("*.jsonl"))]
             for line in path.read_text(encoding="utf-8").splitlines()]
    seen = Counter(w for t in texts for w in re.findall(r"[a-z]+", t.lower()))
    return {w for w, n in seen.items() if n > 1 and (len(w) > 1 or w == "a")}


def is_slip(second, first, known):
    ours, other = (re.findall(r"[a-z]+", t.lower()) for t in (second, first))
    if not ours or not other or re.search(r"\d", second + first) or any(len(w) < 3 for w in ours):
        return False
    near = SequenceMatcher(None, "".join(ours), "".join(other), autojunk=False).ratio()
    return near >= 0.75 and all(w in known for w in ours) and not any(w in known and w not in ours for w in other)


def first_reading(doc, page):
    """The first reading of a page. ICT sheets hold two printed pages, so 'a' and 'b' are the left and right halves."""
    lines = json.loads((SCANS / doc / f"{page[:3]}.json").read_text(encoding="utf-8"))
    if page[3:]:
        middle = SHEET_MIDDLE
        lines = [l for l in lines if (sum(p[0] for p in l["box"]) / 4 < middle) == (page[3:] == "a")]
    return text_of([l for l in lines if "CamScanner" not in l["text"]])


SHEET_MIDDLE = 841.89 / 2 * 200 / 72


def apply(text, some):
    """Put the judge's words into the second reading. some: [(start, end, right words, sure)]."""
    for s, e, right, sure in sorted(some, reverse=True):
        gap = " " if right and s == e and text[s:s + 1].strip() else ""
        text = text[:s] + (right if sure else f"⟦{right}⟧") + gap + text[e:]
    return re.sub(r"(\S+)\s*\[\?\]", r"⟦\1⟧", text).replace("[unreadable]", "⟦unreadable⟧")


def settle(text, page, settled):
    """Take away the marks from words that were looked at again on the picture."""
    for where, marked, right in settled:
        if where == page:
            if text.count(marked) != 1 or "⟦" not in marked:
                raise ValueError(f"{page}: {marked!r} is there {text.count(marked)} times")
            text = text.replace(marked, right)
    return text


def main():
    doc, folder = sys.argv[1], SECOND / sys.argv[1]
    if "--apply" in sys.argv:
        found = json.loads((folder / "differences.json").read_text(encoding="utf-8"))
        judged = json.loads((folder / "judged.json").read_text(encoding="utf-8"))
        missing = [str(d["n"]) for d in found if not d["slip"] and str(d["n"]) not in judged]
        if missing:
            sys.exit(f"not judged yet: {missing}")
        (folder / "final").mkdir(exist_ok=True)
        again = folder / "settled.json"
        settled = json.loads(again.read_text(encoding="utf-8")) if again.exists() else []
        for path in sorted(folder.glob("p*.txt")):
            some = [(d["start"], d["end"], judged[str(d["n"])]["right"], judged[str(d["n"])]["sure"]) for d in found if d["page"] == path.stem and not d["slip"]]
            (folder / "final" / path.name).write_text(settle(apply(path.read_text(encoding="utf-8"), some), path.stem, settled), encoding="utf-8", newline="\n")
        asked = [judged[str(d["n"])] for d in found if not d["slip"]]
        print(f"{doc}: {len(asked)} decisions applied; {sum(not j['sure'] for j in asked)} not sure; {len(settled)} doubts settled by a second look")
        return
    found, letters_read, known = [], 0, vocabulary()
    for path in sorted(folder.glob("p*.txt")):
        second = path.read_text(encoding="utf-8")
        plain = NOTE.sub(lambda m: " " * len(m[0]), second)
        letters_read += len(stream(plain)[0])
        for s, e, ours, other in differences(first_reading(doc, path.stem), plain):
            found.append({"n": len(found) + 1, "page": path.stem, "start": s, "end": e, "second": ours, "first": other, "slip": is_slip(ours, other, known),
                          "before": second[max(0, s - CONTEXT):s], "after": second[e:e + CONTEXT]})
    (folder / "differences.json").write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
    ask = [d for d in found if not d["slip"]]
    print(f"{doc}: {len(found)} differences in {letters_read:,} letters on {len(list(folder.glob('p*.txt')))} pages; "
          f"{len(found) - len(ask)} are slips, {len(ask)} go to the judge")
    for d in ask if "--show" in sys.argv else []:
        print(d["n"], d["page"], "| second:", repr(d["second"][:60]), "| first:", repr(d["first"][:60]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
