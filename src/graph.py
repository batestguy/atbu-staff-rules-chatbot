"""The online steps in LangGraph: search, DeepSeek as manager, source cards, Reader, code check. docs/PLAN.md, "The design".

    .venv\\Scripts\\python.exe src\\graph.py "How many days of casual leave do I get?"      sends the question and the rules found to DeepSeek
                                                                                          (--cards: without Reader, the rules alone)

If DeepSeek is slow, down or makes no sense, the rules are those of the fixed steps (src/steps.py), already in hand by then.
Nothing is stored: there is no checkpointer, so the state goes when the answer is given, and tracing to LangSmith is switched off here.
"""
import os
import sys
import time
from typing import Any, TypedDict

for switch in ("LANGSMITH_TRACING", "LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING"):
    os.environ[switch] = "false"        # before LangGraph is loaded, whatever the machine is set to

from langgraph.graph import END, START, StateGraph

from manager import LAST, Manager, Trouble, first_message, numbered
from steps import CANDIDATES, SHOWN, card, check, topped_up

SECONDS = 8         # from the question to the cards; then the fixed steps take over
WHICH = "Are you senior or junior staff? The rules differ."


class State(TypedDict, total=False):
    turns: list         # what the user has said in this chat
    said: list          # what the assistant answered to each of these but the last, as it was shown; may be left out
    until: float
    manager: Any
    found: list         # the rules of the first search, best first: what the fixed steps would show
    shown: list         # every rule DeepSeek has been shown, in the order of its number
    seen: int           # how many of them it had been shown before it searched again
    asked: list         # the searches DeepSeek wants
    picked: list
    ask: str
    by: str
    trouble: str
    rules: list
    cards: list
    written: str
    explanation: str
    note: str


def build(search, search_again, reader=None, new_manager=Manager, seconds=SECONDS, clock=time.monotonic):
    """search(turns) and search_again(text) give rules, best first. reader(rules, turns, said) gives text (src/reader.py), or leave it out to show the rules alone."""

    def first_search(state):
        until = clock() + seconds
        found = search(state["turns"])
        return {"until": until, "found": found, "shown": found[:CANDIDATES], "manager": new_manager(), "picked": [], "asked": [], "ask": "", "by": "fixed steps", "trouble": ""}

    def manage(state):
        again = bool(state["asked"])
        try:
            if not state["shown"]:
                raise Trouble("nothing found")
            content = first_message(state["turns"], state["shown"]) if not again else (numbered(state["shown"][state["seen"]:], state["seen"] + 1) or "Nothing new was found.") + "\n\n" + LAST
            got = state["manager"].ask(content, len(state["shown"]), not again, state["until"] - clock())
        except Trouble as e:
            return {"trouble": str(e), "asked": [], "picked": []}
        if "search" in got:
            return {"asked": got["search"]}
        return {"picked": [state["shown"][n - 1] for n in got["rules"]], "ask": WHICH if got["ask_group"] else "", "by": "manager"}

    def more(state):
        known = {r["id"] for r in state["shown"]}
        new = []
        for text in state["asked"]:
            for r in search_again(text)[:CANDIDATES // 2]:
                if r["id"] not in known:
                    known.add(r["id"])
                    new.append(r)
        return {"shown": state["shown"] + new, "seen": len(state["shown"])}

    def show(state):
        by_id = {r["id"]: r for r in [*state["found"], *state["shown"]]}
        rules = [by_id[i] for i in topped_up([r["id"] for r in state["picked"]], [r["id"] for r in state["found"]], SHOWN)]
        return {"rules": rules, "cards": [card(r) for r in rules]}

    def explain(state):
        return {"written": reader(state["rules"], state["turns"], state.get("said") or ()) if reader and not state["ask"] else ""}

    def look_over(state):
        return check(state["written"], state["rules"], state["turns"])

    g = StateGraph(State)
    for label, step in (("search", first_search), ("manage", manage), ("search again", more), ("show the cards", show), ("explain", explain), ("check", look_over)):
        g.add_node(label, step)
    g.add_edge(START, "search")
    g.add_edge("search", "manage")
    g.add_conditional_edges("manage", lambda s: "search again" if s["asked"] and s["by"] != "manager" and not s["trouble"] else "show the cards", ["search again", "show the cards"])
    g.add_edge("search again", "manage")
    g.add_edge("show the cards", "explain")
    g.add_edge("explain", "check")
    g.add_edge("check", END)
    return g.compile()


def our_search():
    from search import open_search, query
    s = open_search()
    pick = lambda order: [s.clauses[i] for i in order]
    return (lambda turns: pick(s.ranked(query(turns)))), (lambda text: pick(s.ranked(text, second=False)))


def printed(got):
    print("\n" + "\n".join(w for w in (got["ask"], got["explanation"], got["note"]) if w) + "\n")
    for c in got["cards"]:
        print("-", c["name"], "|", " ".join(c["text"].split())[:110])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    from reader import Reader
    turns = [a for a in sys.argv[1:] if a != "--cards"]
    reader = None if "--cards" in sys.argv else Reader()
    app = build(*our_search(), reader)
    got, began = {}, time.monotonic()
    for step in app.stream({"turns": turns}, stream_mode="updates"):       # the cards are there long before the explanation
        for label, new in step.items():
            got |= new or {}
            print(f"{time.monotonic() - began:5.1f} s  {label}" + (f": {got['by']}" + (f" ({got['trouble']})" if got["trouble"] else "") if label == "manage" else ""))
    if reader:
        print("Reader:", reader.trouble or reader.last)
        reader.close()
    printed(got)


if __name__ == "__main__":
    main()
