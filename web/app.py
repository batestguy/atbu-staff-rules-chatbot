"""The web page: a question box, the rules found, and Reader's explanation under the question. On this computer only, until the owner orders otherwise.

    .venv\\Scripts\\python.exe web\\app.py              then open http://127.0.0.1:8100
    .venv\\Scripts\\python.exe web\\app.py --alone      without DeepSeek: the fixed steps choose the rules, and nothing leaves the laptop

Nothing is kept: no question is written to a file or a log. The chat lives in the visitor's page and goes when it is closed. The page sends the earlier
questions and answers along each time. The rules are sent as soon as they are found, the explanation when it is ready.
"""
import json
import sys
import threading
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "src"))

from prompts import BOOK
from score_practice import split

RAW, PRIVATE = HERE.parent / "data" / "raw", HERE / "private"       # neither is in git: the PDFs, and the crest, photographs, names and page pictures
PORT, HOSTS = 8100, ["127.0.0.1", "localhost"]
AT_ONCE = 5                     # questions under way or waiting for Reader, which explains one at a time; then the page says it is busy
QUESTION, ANSWER, TURNS = 600, 3000, 6      # letters in a question and in an answer, questions in one chat
HEADERS = {"Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
           "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}


class Chat(BaseModel):
    turns: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=QUESTION)]]
    said: list[Annotated[str, StringConstraints(max_length=ANSWER)]] = []

    @model_validator(mode="after")
    def fits(self):
        if not 1 <= len(self.turns) <= TURNS or len(self.said) != len(self.turns) - 1:
            raise ValueError("turns and answers do not fit together")
        return self


def in_turn(reader):
    """Reader explains one question at a time; the time it may take is counted from when its turn comes."""
    lock = threading.Lock()

    def explain(*given):
        with lock:
            return reader(*given)
    return explain


def steps(graph, chat):
    """First the rules, then what may be shown of the explanation, with the rules it names."""
    got = {}
    try:
        for step in graph.stream({"turns": chat.turns, "said": chat.said}, stream_mode="updates"):
            for label, new in step.items():
                got |= new or {}
                if label == "show the cards":
                    yield {"step": "rules", "rules": got["cards"], "ask": got["ask"]}
        named = split(got["explanation"])[1] if got["explanation"] else set()
        body = split(got["explanation"])[0] if named else got["explanation"]
        yield {"step": "answer", "ask": got["ask"], "explanation": body, "whole": got["explanation"], "note": "" if got["ask"] else got["note"],
               "used": [c["id"] for c in got["cards"] if c["name"] in named]}
    except Exception as e:      # the kind of fault only: its text could hold the question
        print("fault:", type(e).__name__, file=sys.stderr)
        yield {"step": "trouble"}


def create(graph, hosts=HOSTS):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    places = threading.BoundedSemaphore(AT_ONCE)

    @app.middleware("http")
    async def careful(request: Request, go_on):
        reply = await go_on(request)
        reply.headers.update(HEADERS)
        reply.headers.setdefault("Cache-Control", "no-cache")
        return reply

    @app.exception_handler(RequestValidationError)
    async def unfit(request, e):        # FastAPI's own reply repeats what was sent
        return JSONResponse({"step": "unfit"}, 422)

    @app.get("/")
    def page():
        return FileResponse(HERE / "static" / "index.html")

    @app.post("/ask")
    def ask(chat: Chat):
        def lines():        # the place is taken here and not before, so that it is given back even if the visitor has left already
            if not places.acquire(blocking=False):
                yield json.dumps({"step": "busy"}) + "\n"
                return
            try:
                for s in steps(graph, chat):
                    yield json.dumps(s, ensure_ascii=False) + "\n"
            finally:
                places.release()
        return StreamingResponse(lines(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})

    @app.get("/about")
    def about():
        return FileResponse(HERE / "static" / "about.html")

    @app.get("/people")
    def people():
        """Who stands behind it: {statement: [words], people: [{name, position, photo}]}. The names stay out of git, so the page asks for them."""
        file = PRIVATE / "people.json"
        return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}

    @app.get("/documents/{doc_id}.pdf")
    def document(doc_id: str):
        """A rule book to download. Only those that are searched: never the two drafts."""
        file = RAW / f"{doc_id}.pdf"
        if doc_id not in BOOK or not file.exists():
            raise HTTPException(404)
        return FileResponse(file, media_type="application/pdf", filename=f"ATBU {BOOK[doc_id].removeprefix('ATBU ')}.pdf")

    @app.get("/pictures/{file}")
    def picture(file: str):
        folder = PRIVATE / "pictures"
        if not folder.is_dir() or file not in {f.name for f in folder.iterdir()}:       # the page also works without them
            raise HTTPException(404)
        return FileResponse(folder / file)

    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    return app


class Alone:
    """In place of DeepSeek: always says no, so the fixed steps choose the rules."""

    def ask(self, *_):
        from manager import Trouble
        raise Trouble("not asked")


def main():
    import uvicorn

    from graph import build, our_search
    from manager import Manager
    from reader import Reader
    print("Loading the search and Reader...")
    with Reader() as reader:
        graph = build(*our_search(), in_turn(reader), Alone if "--alone" in sys.argv else Manager)
        print(f"Open http://127.0.0.1:{PORT}   (Ctrl+C stops it)", flush=True)
        uvicorn.run(create(graph), host="127.0.0.1", port=PORT, access_log=False, log_level="warning")


if __name__ == "__main__":
    main()
