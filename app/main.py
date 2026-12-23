"""The API. It stores nothing: the browser sends the story each time, and every check runs again.

Run: uvicorn app.main:app --port 8000
"""

import json
import logging
import queue
import time
from collections import defaultdict, deque
from collections.abc import Iterator
from datetime import date
from functools import lru_cache
from threading import Lock, Thread

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from app.agent import Agent, FollowUp
from app.assistant import MAX_LETTERS, Assistant, Reply, urgent_key
from app.budget import budget
from app.config import get_settings
from app.ingest import load_corpus
from app.messages import say
from app.rules import load_rules
from app.schema import LegalProvision, RetrievedContext
from app.search import LawSearch
from app.tools import DraftFields, write_draft
from app.versions import release

log = logging.getLogger(__name__)
app = FastAPI(title="SAATH", docs_url=None, redoc_url=None, openapi_url=None)


@lru_cache
def services() -> tuple[Assistant, Agent]:
    corpus = load_corpus()
    engine, rules = LawSearch(corpus), load_rules(corpus)
    version = release()["release"]
    return Assistant(engine, corpus, rules, release=version), Agent(engine, rules, release=version)


class Limiter:
    """Slows down anyone sending too many messages. Each running copy of the API counts separately, so this
    protects against accidents, not a determined attacker: that needs a shared store or Vercel's firewall."""

    def __init__(self, per_minute: int = 6, per_day: int = 60, everyone_per_minute: int = 20):
        self.per_minute, self.per_day, self.everyone = per_minute, per_day, everyone_per_minute
        self._seen: dict[str, deque[float]] = defaultdict(deque)
        self._all: deque[float] = deque()
        self._lock = Lock()

    def allow(self, who: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            mine = self._seen[who]
            while mine and now - mine[0] > 86_400:
                mine.popleft()
            while self._all and now - self._all[0] > 60:
                self._all.popleft()
            recent = sum(now - t < 60 for t in mine)
            if recent >= self.per_minute or len(mine) >= self.per_day or len(self._all) >= self.everyone:
                return False
            mine.append(now)
            self._all.append(now)
            if len(self._seen) > 5000:  # forget old visitors so memory stays small
                for key in [k for k, v in self._seen.items() if not v or now - v[-1] > 3600]:
                    del self._seen[key]
            return True


limiter = Limiter()


def check_limit(request: Request) -> None:
    # Vercel sets x-real-ip itself. It is kept in memory only, never logged.
    who = request.headers.get("x-real-ip") or (request.client.host if request.client else "unknown")
    if not limiter.allow(who):
        raise HTTPException(429, "Too many messages. Please wait a minute. In danger, call 112 or 181.")


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChatIn(Body):
    message: str = Field(min_length=1, max_length=MAX_LETTERS + 2000)  # a little more, so danger is still checked
    on: date | None = None
    offline: bool = False  # she chose not to use the AI


class FollowUpIn(Body):
    story: str = Field(max_length=MAX_LETTERS + 2000)
    message: str = Field(min_length=1, max_length=2000)
    on: date | None = None
    offline: bool = False


class DraftIn(Body):
    fields: DraftFields
    confirmed: bool


def law(c: RetrievedContext, why: str = "", missing: str | None = None) -> dict:
    s = c.source
    is_law = isinstance(s, LegalProvision)
    return {
        "id": s.doc_id,
        "name": f"{s.act_name}, section {s.section_number}" if is_law else s.title,
        "title": s.title if is_law else s.topic,
        "text": s.text,
        "official": s.text_kind.value == "official",
        "old_law": is_law and s.repealed_on is not None,
        "url": str(s.source_url) if s.source_url else None,
        "why": why,
        "missing": missing,
    }


def lines(helplines) -> list[dict]:
    return [{"number": h.number, "name": h.name, "use_for": h.use_for} for h in helplines]


def urgent_text(r: Reply | FollowUp) -> list[str]:
    key = urgent_key(r.danger, r.self_harm)
    return [say(key, r.language)] if key else []


def reply_json(r: Reply) -> dict:
    out = {
        "language": r.language.value,
        "urgent": urgent_text(r),
        "helplines": lines(r.helplines),
        "safety": say("safety", r.language) if r.safety and not r.message else "",
        "message": r.message,
        "contacts": lines(r.contacts),
        "questions": r.questions,
        "ask": say("ask", r.language) if r.questions else "",
        "hidden": r.hidden,
        "double_checked": r.double_checked,
        "offline": r.offline,
        "incident_date": r.incident_date.isoformat() if r.incident_date else None,
        "related": [law(c) for c in r.related],
        "answer": None,
        "trace": r.trace.summary() if r.trace else None,
    }
    if r.result:
        by_id = {c.source.doc_id: c for c in r.result.sources}
        a = r.result.answer
        out["answer"] = {
            "summary": a.summary,
            "topic": a.domain.value,
            "steps": [s.model_dump(mode="json") for s in a.action_plan],
            "laws": [law(by_id[c.source_id], c.why_it_applies, c.missing_fact) for c in a.citations if c.source_id in by_id],
        }
    return out


@app.get("/api/health")
def health() -> dict:
    assistant, _ = services()
    return {"ok": True, "laws": len(assistant.engine.records), "ai_key": get_settings().gemini_api_key is not None and budget.left(), "release": release()["release"]}


@app.get("/api/helplines")
def helplines() -> list[dict]:
    return lines(services()[0].rules.helplines.values())


@app.post("/api/chat")
def chat(body: ChatIn, request: Request) -> StreamingResponse:
    """One JSON object per line: each finished step, helplines and laws as soon as they are ready, then the checked reply."""
    check_limit(request)
    events: queue.Queue = queue.Queue()

    def work() -> None:
        try:
            reply = services()[0].respond(
                body.message,
                body.on,
                progress=lambda name: events.put({"step": name}),
                use_ai=not body.offline and budget.left(),
                on_help=lambda r: events.put({"help": {"urgent": urgent_text(r), "helplines": lines(r.helplines)}}),
                on_laws=lambda r, kept: events.put(
                    {"laws": [law(c, v.reason) for c, v in kept], "safety": say("safety", r.language) if r.safety else ""}
                ),
            )
            events.put({"reply": reply_json(reply)})
        except Exception as e:  # respond() never raises; this covers loading and formatting
            log.error("Chat failed (%s)", type(e).__name__)
            events.put({"error": "Something went wrong. In danger, call 112 or 181. For free legal help, call 15100."})
        events.put(None)

    def stream() -> Iterator[str]:
        Thread(target=work, daemon=True).start()
        while (event := events.get()) is not None:
            yield json.dumps(event, ensure_ascii=False) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})


@app.post("/api/followup")
def followup(body: FollowUpIn, request: Request) -> dict:
    check_limit(request)
    r = services()[1].respond(body.story, body.message, body.on, use_ai=not body.offline and budget.left())
    return {
        "urgent": urgent_text(r),
        "helplines": lines(r.helplines),
        "safety": say("safety", r.language) if r.safety and not r.self_harm else "",
        "text": r.text,
        "contacts": lines(r.contacts),
        "tools": r.tools_used,
        "offline": r.offline,
        "laws": [law(c) for c in r.sources],
        "draft": r.draft.model_dump(mode="json") if r.draft else None,
        "trace": r.trace.summary() if r.trace else None,
    }


@app.post("/api/draft")
def draft(body: DraftIn) -> dict:
    """The final letter, only after she confirms the facts. No AI is involved, so her name stays on our server."""
    if not body.confirmed:
        raise HTTPException(400, "Please check the facts and confirm them first.")
    return {"text": write_draft(body.fields)}
