"""The fixed steps: search, source cards, Reader, code check. No DeepSeek and no LangGraph: this is what the phone runs offline, and what the web page
falls back on. Nothing is kept: no question is written to a file or a log. Copy to the phone with care, keep it simple."""
import csv
import re
from functools import lru_cache

from check_questions import ROOT, numbers
from prompts import BOOK, name
from score_practice import kind, split
from sums import Unreadable, has_figure, settle, worked_out

SHOWN, CANDIDATES = 8, 20       # rules given to the staff member and Reader; rules the manager may choose from
STATUS = "Not confirmed as in force. Check with the Registry."
WORKED_OUT = "Worked out by the assistant, check the rule: "
HIDDEN = "The explanation was hidden because it does not name one of the rules below. Please read the rules."
HIDDEN_SUM = "The explanation was hidden because a sum in it could not be checked. Please read the rules."
HIDDEN_FIGURE = "This answer needs a date or an amount worked out, and the assistant does not do that reliably. Please work it out from the rules below, or ask the Registry."
COMPARE = "The assistant does not say yes or no here, because that depends on the number or date in your question. Please compare it with the rules below, or ask the Registry."
NOT_COVERED = "None of the rules found seems to answer this. Please ask the Registry."
NO_READER = "Please read the rules below."


@lru_cache
def links():
    with open(ROOT / "data" / "manifest.csv", encoding="utf-8", newline="") as f:
        return {r["doc_id"]: r["source"] for r in csv.DictReader(f)}


def card(clause):
    """What is shown for a rule: its exact words, where they stand, how sure we are of them, and ATBU's own PDF."""
    return {"id": clause["id"], "name": name(clause), "document": BOOK[clause["doc_id"]], "section": clause["section"], "title": clause.get("section_title") or "", "kind": clause.get("kind", ""), "page": clause["page_start"],
            "comes_under": clause.get("lead_in") or "", "text": clause["text"], "version": clause.get("version", ""), "label": clause.get("label") or "",
            "status": STATUS, "link": f"{links()[clause['doc_id']]}#page={clause['page_start']}" if clause["doc_id"] in links() else ""}


VERDICT = re.compile(r"(?:yes|no|not yet)\b", re.I)


def no_verdict(body):
    """An explanation without its "yes" or "no" and without the conclusion drawn from it; the rule's limit stays. "" if nothing is left."""
    if not (m := VERDICT.match(body)):
        return body
    rest = body[m.end():]
    rest = rest[1:] if rest[:1] in ".;:" else re.sub(r"^.*?[.!?](?=\s|$)", "", rest, count=1, flags=re.S)        # "Yes, you may." goes as a whole
    rest = re.sub(r"(?:^|(?<=[.!?]))\s*(?:So|Therefore|Thus|Hence)\b.*?[.!?](?=\s|$)", "", rest, flags=re.S)
    # "You have 2 weeks left, so ..." is about the person, not the rule: it goes as a whole. "You need 3 years, so ..." keeps the rule.
    rest = re.sub(r"(?:^|(?<=[.!?]))\s*(?:You (?:have|had|are|were)|Your)\b(?:[^.!?]|[.](?=\d))*?,? (?:so|therefore|thus|hence|which means)\b(?! (?:that|as)\b).*?[.!?](?=\s|$)", "", rest, flags=re.S)
    rest = re.sub(r",? (?:and |but )?(?:so|therefore|thus|hence|which means)\b(?! (?:that|as)\b).*?(?=[.!?](?:\s|$)|$)", "", rest, flags=re.S)
    rest = re.sub(r",? (?:and|but|while) you (?:only |now |already |still )?(?:have|had|are|were|meet|met|qualify)\b.*?(?=[.!?](?:\s|$)|$)", "", rest, flags=re.S)
    return rest.strip()


def check(written, rules, turns):
    """What may be shown of Reader's words. An explanation without the name of a rule that was shown is hidden, and so is one with a date or a
    figure that stands in neither the rules nor the question: Reader worked it out, and it is wrong too often (docs/PLAN.md, 2027-01-02). Only a sum between braces
    is done by code (src/sums.py) and may be shown, with a note; one that cannot be checked hides the explanation. The Reader in use writes none.
    If the question holds a number or a date, "yes" or "no" is left out (no_verdict): it was right for only 10 of 18 such answers."""
    if not written:
        return {"explanation": "", "note": NO_READER}
    written = written.strip()
    if kind(written) == "asked back":
        return {"explanation": written.strip(), "note": ""}
    if kind(written) == "declined":
        return {"explanation": "", "note": NOT_COVERED}
    body, named = split(written)
    if not named <= {name(r) for r in rules}:
        return {"explanation": "", "note": HIDDEN}
    given = " ".join([f"{r.get('lead_in') or ''} {r['text']}" for r in rules] + list(turns))
    try:
        (shown, results), (body, _) = settle(written.strip(), given), settle(body, given)
    except Unreadable:
        return {"explanation": "", "note": HIDDEN_SUM}
    if worked_out(body, f"{given} | {' | '.join(results)}"):
        return {"explanation": "", "note": HIDDEN_FIGURE}
    done = [r for r in dict.fromkeys(results) if numbers(r)]        # not "less than"
    notes = [WORKED_OUT + ", ".join(done)] if done else []
    if VERDICT.match(body) and has_figure(" | ".join(turns)):
        if not (left := no_verdict(body)):
            return {"explanation": "", "note": COMPARE}
        shown, notes = left + shown[len(body):], [COMPARE, *notes]
    return {"explanation": shown, "note": " ".join(notes)}


def topped_up(picked, found, n=SHOWN):
    """The picked rules first, then the search's own order, until there are n."""
    return list(dict.fromkeys([*picked, *found]))[:n]


def answer(turns, search, reader=None, said=()):
    """turns: what the user has said in this chat, oldest first; said: what the assistant answered to each but the last, as it was shown.
    search(turns) gives rules, best first. reader(rules, turns, said) gives text (src/reader.py)."""
    rules = search(turns)[:SHOWN]
    return {"rules": rules, "cards": [card(r) for r in rules], **check(reader and reader(rules, turns, said), rules, turns), "ask": "", "by": "fixed steps"}
