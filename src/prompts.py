"""The instructions given to the model. Training, testing, the web page and the phone must all use these exact words."""
import re

MEMORY = ("You explain the staff rules of Abubakar Tafawa Balewa University, Bauchi, in plain English. "
          "Say which rule book and section you used. If you need to know something first, such as senior or junior staff, ask. "
          "If the rules do not cover the question, say so and do not guess.")
READER = ("You explain the rules and policies of Abubakar Tafawa Balewa University, Bauchi, in plain English. "
          "Use only the rules you are given and say which one you used. If you need to know something first, such as senior or "
          "junior staff, ask. If the rules given do not answer the question, say so and do not guess.")
BOOK = {"cos-senior-2017": "Senior staff rules", "cos-junior-2017": "Junior staff rules", "guidelines-pg-2025": "Postgraduate regulations 2025",
        "policy-ai": "AI policy", "policy-research-ethics": "Research ethics policy 2022", "policy-ip": "Intellectual property policy 2022",
        "policy-ict": "ICT policy 2021-2025", "laws-establishment": "ATBU Act"}


def name(clause):
    """'ATBU Act, section 4(2), page 9'. The page is the page of the PDF; the ICT policy's printed number is given too, as its scan is a booklet."""
    place = clause["section"] if re.match(r"(?!App)[A-Z]", clause["section"]) else f"section {clause['section']}"
    printed = f" (printed page {clause['printed_page']})" if "printed_page" in clause else ""
    return f"{BOOK[clause['doc_id']]}, {place}, page {clause['page_start']}{printed}"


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
