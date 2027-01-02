"""The web page's server, with invented rules and a made-up Reader: no model is loaded and nothing is sent."""
import json
import re
import sys
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "web")]

import app as web
from graph import WHICH, build
from manager import Manager
from prompts import BOOK, name

RULES = [{"id": f"r{n}", "doc_id": "cos-senior-2017", "section": str(n), "section_title": f"Boat {n}", "page_start": n, "kind": "clause", "text": f"Boat {n} leaves\nat {n + 30} minutes past.", "lead_in": ""} for n in range(1, 13)]
SECRET = "Does my boat Zanzibar leave?"


def page(reader=None, search=lambda turns: RULES, manager=web.Alone):
    return TestClient(web.create(build(search, lambda text: [], reader or (lambda *_: f"At 32 past.\n\nSource: {name(RULES[1])}."), manager)), base_url="http://127.0.0.1:8100")


def ask(client, *turns, said=()):
    reply = client.post("/ask", json={"turns": list(turns), "said": list(said)})
    return reply, [json.loads(line) for line in reply.text.splitlines()]


def test_the_rules_come_first_and_then_the_explanation_with_its_rule():
    reply, (rules, answer) = ask(page(), SECRET)
    assert rules["step"] == "rules" and [r["id"] for r in rules["rules"]] == [f"r{n}" for n in range(1, 9)]
    assert rules["rules"][0]["title"] == "Boat 1" and rules["rules"][0]["kind"] == "clause" and "Not confirmed" in rules["rules"][0]["status"]
    assert answer["explanation"] == "At 32 past." and answer["used"] == ["r2"] and answer["whole"].endswith(f"Source: {name(RULES[1])}.")
    assert reply.headers["cache-control"] == "no-store" and "default-src 'none'" in reply.headers["content-security-policy"]


def test_reader_gets_the_earlier_answers():
    seen = []
    ask(page(lambda *given: seen.append(given) or ""), "Boat 1?", "And boat 2?", said=["At 31 past."])
    assert list(seen[0][1]) == ["Boat 1?", "And boat 2?"] and list(seen[0][2]) == ["At 31 past."]


def test_a_hidden_explanation_comes_with_its_note_only():
    _, (_, answer) = ask(page(lambda *_: f"At 59 past.\n\nSource: {name(RULES[1])}."), SECRET)
    assert answer["explanation"] == "" and answer["whole"] == "" and answer["note"] and answer["used"] == [] and "59" not in json.dumps(answer)


def test_senior_or_junior():
    def send(body, seconds):
        return {"choices": [{"message": {"content": '{"rules": [1], "ask_group": true}'}}], "usage": {}}
    _, (rules, answer) = ask(page(manager=lambda: Manager(send)), SECRET)
    assert rules["ask"] == answer["ask"] == WHICH and answer["note"] == ""


def test_a_fault_says_nothing_about_the_question(capsys):
    def broken(turns):
        raise RuntimeError(turns[0])
    reply, lines = ask(page(search=broken), SECRET)
    assert lines == [{"step": "trouble"}]
    out = capsys.readouterr()
    assert "RuntimeError" in out.err and "Zanzibar" not in out.err + out.out + reply.text


@pytest.mark.parametrize("body", [{"turns": []}, {"turns": ["  "]}, {"turns": ["Zanzibar" * 100]}, {"turns": ["a", "b"]}, {"turns": ["Zanzibar"], "said": ["x"]}, {"turns": ["a"] * 7, "said": ["b"] * 6}, {}])
def test_what_does_not_fit_is_refused_without_repeating_it(body):
    reply = page().post("/ask", json=body)
    assert reply.status_code == 422 and reply.json() == {"step": "unfit"}


def test_another_site_cannot_use_it():
    body = json.dumps({"turns": ["Boat 1?"]})
    assert page().post("/ask", content=body, headers={"Content-Type": "text/plain"}).status_code == 422       # a browser sends json to another site only if that site agrees
    assert page().post("/ask", json={"turns": ["Boat 1?"]}, headers={"Host": "elsewhere.example"}).status_code == 400
    assert web.HOSTS == ["127.0.0.1", "localhost"]


def test_too_many_at_once_and_every_place_is_given_back(monkeypatch):
    monkeypatch.setattr(web, "AT_ONCE", 1)
    inside, go = threading.Event(), threading.Event()

    def slow(*_):
        inside.set()
        go.wait(10)
        return ""
    client, first = page(slow), []
    t = threading.Thread(target=lambda: first.append(ask(client, "Boat 1?")[1]))
    t.start()
    assert inside.wait(10)
    assert ask(client, "Boat 2?")[1] == [{"step": "busy"}]
    go.set()
    t.join(10)
    assert first[0][-1]["step"] == "answer"
    for _ in range(3):
        assert ask(client, "Boat 3?")[1][-1]["step"] == "answer"


def test_reader_explains_one_question_at_a_time():
    now, most, lock = [0], [0], threading.Lock()

    def reader(*_):
        with lock:
            now[0] += 1
            most[0] = max(most[0], now[0])
        threading.Event().wait(0.02)
        with lock:
            now[0] -= 1
    one = web.in_turn(reader)
    many = [threading.Thread(target=one) for _ in range(5)]
    [t.start() for t in many]
    [t.join() for t in many]
    assert most[0] == 1


def test_the_page_says_what_it_must_and_loads_nothing_from_elsewhere():
    client = page()
    html, about, css = client.get("/").text, client.get("/about").text, client.get("/static/style.css").text
    js = client.get("/static/app.js").text + client.get("/static/about.js").text
    before = html[:html.index('id="send"')] + html[html.index('id="care"'):html.index('id="fresh"')]
    assert "Leave out names and private details" in before       # what else is said about DeepSeek is the owner's decision (docs/PLAN.md, 2027-01-02)
    chart = about[about.index('<figure class="chart"'):].split("</figure>")[0]
    assert all(chart.count(w) >= 2 for w in ("DeepSeek", "outside service", "LangGraph", "LoRA on Qwen3.5-2B", "Fine-tuning", "RAG"))       # in the wide drawing and the tall one
    for made in ("architecture-computer.png", "architecture-phone.png"):
        assert f"/static/{made}" in about and client.get(f"/static/{made}").content.startswith(b"\x89PNG")
    for doc, book in BOOK.items():
        assert f'<a data-book="{book}" href="/documents/{doc}.pdf" download>' in html and f'[data-book="{book}"]' in css or book == "Senior staff rules"
    for text in (html, about):
        assert "trial version" in text.lower() and "Directorate of Academic Planning" in text and "ATBU Rules Companion" in text and not re.search(r'(?:src|href)="(?:https?:)?//', text)
    assert "http" not in css and "@import" not in css
    assert "innerHTML" not in js and "localStorage" not in js and "sessionStorage" not in js and "cookie" not in js


def test_only_the_searched_documents_can_be_downloaded(monkeypatch, tmp_path):
    for doc in ("policy-ai", "policy-advancement"):
        (tmp_path / f"{doc}.pdf").write_bytes(b"%PDF boats")
    monkeypatch.setattr(web, "RAW", tmp_path)
    got = page().get("/documents/policy-ai.pdf")
    assert got.content == b"%PDF boats" and got.headers["content-disposition"].startswith("attachment") and "AI" in got.headers["content-disposition"]
    for other in ("policy-advancement", "laws-establishment", "..%2Fmanifest", "manifest"):       # a draft, one that is not there, and no others
        assert page().get(f"/documents/{other}.pdf").status_code == 404


def test_names_come_from_a_file_that_is_not_in_git(monkeypatch, tmp_path):
    monkeypatch.setattr(web, "PRIVATE", tmp_path)
    assert page().get("/people").json() == {}
    (tmp_path / "people.json").write_text('[{"name": "Captain Boat"}]', encoding="utf-8")
    assert page().get("/people").json() == [{"name": "Captain Boat"}]
    assert page().get("/pictures/..%2Fpeople.json").status_code == 404
    assert "web/private/" in (ROOT / ".gitignore").read_text(encoding="utf-8")
