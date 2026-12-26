"""The instructions given to the model. Training, testing, the web page and the phone must all use these exact words."""

MEMORY = ("You explain the staff rules of Abubakar Tafawa Balewa University, Bauchi, in plain English. "
          "Say which rule book and section you used. If you need to know something first, such as senior or junior staff, ask. "
          "If the rules do not cover the question, say so and do not guess.")
READER = ("You explain the staff rules of Abubakar Tafawa Balewa University, Bauchi, in plain English. "
          "Use only the rules you are given and say which one you used. If you need to know something first, such as senior or "
          "junior staff, ask. If the rules given do not answer the question, say so and do not guess.")
BOOK = {"senior": "Senior staff rules", "junior": "Junior staff rules"}


def name(clause):
    return f"{BOOK[clause['staff_group']]}, section {clause['section']}, page {clause['page_start']}"


def with_rules(clauses, question):
    """What the Reader sees: each clause with its name and the words it depends on, then the question."""
    shown = [f"[{name(c)}]\n" + (f"(Comes under: {' '.join(c['lead_in'].split())})\n" if c["lead_in"] else "")
             + (c["text"] if c["kind"] == "table" else " ".join(c["text"].split())) for c in clauses]
    return "RULES\n\n" + "\n\n".join(shown) + f"\n\nQUESTION: {question}"


def with_source(answer, clauses):
    """Add the source to an answer. A question back to the user, or 'not covered', has none."""
    if not clauses or answer.rstrip().endswith("?"):
        return answer
    return answer.rstrip() + ("\n\nSource: " if len(clauses) == 1 else "\n\nSources: ") + "; ".join(map(name, clauses)) + "."
