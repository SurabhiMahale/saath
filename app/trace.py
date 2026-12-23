"""One trace for each answer: the time of each step, and the model, tokens and result of each AI call.

A trace must never hold her words. Every field below is a number, a fixed label or a class name, and anything else is
rejected, so a mistake elsewhere in the code loses the trace instead of saving her story.

Each trace is one line of JSON, in logs/traces.jsonl or, on Vercel, in the function's log.
Summary: python -m app.trace_report
"""

import json
import logging
import os
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timezone
from functools import lru_cache, wraps
from pathlib import Path
from threading import Lock
from typing import Annotated, Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.budget import budget
from app.config import get_settings

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
_write_lock = Lock()

StepName = Literal[
    "danger", "privacy", "understand", "refuse", "search", "fit", "write", "check", "done", "offline", "agent", "tools", "review",
]  # fmt: skip
ToolName = Literal["search_law", "calculate_deadline", "find_authority", "evidence_checklist", "draft_document", "unknown"]
Label = Annotated[str, Field(pattern=r"^[A-Za-z0-9._-]{1,60}$")]  # no spaces, so no sentence fits
Count = Annotated[int, Field(ge=0)]


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class Step(Row):
    name: StepName
    seconds: float


class Call(Row):
    step: StepName | None
    kind: Literal["chat", "embedding"]
    model: Label
    backup: bool = False
    seconds: float
    tokens_in: Count = 0
    tokens_out: Count = 0  # includes thinking tokens, which are also paid for
    error: Label | None = None


class Trace(Row):
    id: Label = Field(default_factory=lambda: uuid4().hex[:12])
    at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc).replace(second=0, microsecond=0))
    release: Label = "unknown"
    kind: Literal["plan", "followup"]
    outcome: Literal["answer", "fixed_message", "offline", "failed"] = "failed"
    seconds: float = 0
    first_laws: float | None = None  # seconds until the first laws were on screen
    steps: list[Step] = []
    calls: list[Call] = []
    unfinished_calls: Count = 0  # slower models we stopped waiting for: they may cost money, but we never see their tokens
    laws_found: Count = 0
    laws_kept: Count = 0
    rewrites: Count = 0
    limits_removed: Count = 0
    tools: list[ToolName] = []

    def cost(self) -> float | None:
        """Estimated dollars at paid prices. None if a price is missing, because a wrong low number is worse than none."""
        total = 0.0
        for c in self.calls:
            price = price_of(c.model, self.at.date())
            if price is None:
                return None
            total += (c.tokens_in * price[0] + c.tokens_out * price[1]) / 1_000_000
        return total

    def summary(self) -> dict:
        """For the website: how this answer was made."""
        return {
            "seconds": round(self.seconds, 1),
            "first_laws": None if self.first_laws is None else round(self.first_laws, 1),
            "steps": [{"name": s.name, "seconds": round(s.seconds, 1)} for s in self.steps],
            "ai_calls": sum(c.kind == "chat" and not c.error for c in self.calls),
            "tokens": sum(c.tokens_in + c.tokens_out for c in self.calls),
            "cost": None if (cost := self.cost()) is None else round(cost, 5),
            "models": sorted({c.model for c in self.calls if c.kind == "chat" and not c.error}),
            "laws_found": self.laws_found,
            "laws_kept": self.laws_kept,
            "limits_removed": self.limits_removed,
            "release": self.release,
        }


_now: ContextVar[Trace | None] = ContextVar("trace", default=None)
_step: ContextVar[StepName | None] = ContextVar("step", default=None)


@lru_cache
def _prices() -> list[dict]:
    return json.loads((ROOT / "data" / "prices.json").read_text(encoding="utf-8"))["prices"]


def price_of(model: str, day: date) -> tuple[float, float] | None:
    rows = [p for p in _prices() if p["model"] == model and date.fromisoformat(p["from"]) <= day]
    return (rows[-1]["input"], rows[-1]["output"]) if rows else None


@contextmanager
def recording(kind: Literal["plan", "followup"], release: str) -> Iterator[Trace]:
    """Trace everything inside the block, then save it."""
    trace, began = Trace(kind=kind, release=release), time.monotonic()
    token = _now.set(trace)
    try:
        yield trace
    finally:
        _now.reset(token)
        trace.seconds = time.monotonic() - began
        budget.add(trace.cost(), trace.unfinished_calls + sum(c.error == "APITimeoutError" for c in trace.calls))
        save(trace)


@contextmanager
def step(name: StepName) -> Iterator[None]:
    trace, began, token = _now.get(), time.monotonic(), _step.set(name)
    try:
        yield
    finally:
        _step.reset(token)
        if trace is not None:
            trace.steps.append(Step(name=name, seconds=time.monotonic() - began))


def timed(name: StepName, work: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(work)
    def run(*args: Any) -> Any:
        with step(name):
            return work(*args)

    return run


def note(**changes: Any) -> None:
    """Set counts on the current trace. Never stops an answer."""
    if (trace := _now.get()) is None:
        return
    for key, value in changes.items():
        try:
            setattr(trace, key, value)
        except ValueError:
            log.error("Trace field %s was rejected", key)  # not the value: it may be her words


def call(model: str, seconds: float, usage: Any = None, error: str | None = None, kind: str = "chat", backup: bool = False) -> None:
    """Add an AI call. `usage` is the provider's token count, if it gave one."""
    if (trace := _now.get()) is None:
        return
    tokens_in = getattr(usage, "prompt_tokens", 0) or 0
    total = getattr(usage, "total_tokens", 0) or 0
    try:
        row = Call(
            step=_step.get(), kind=kind, model=model, backup=backup, seconds=seconds, tokens_in=tokens_in,
            tokens_out=max(total - tokens_in, 0), error=error,
        )  # fmt: skip
        trace.calls.append(row)
    except ValueError:
        log.error("A trace call was rejected")


def unfinished(count: int) -> None:
    if (trace := _now.get()) is not None:
        trace.unfinished_calls += count


def save(trace: Trace) -> None:
    where = get_settings().trace_file
    if where == "off":
        return
    try:
        line = trace.model_dump_json()
        with _write_lock:
            if where == "-" or os.environ.get("VERCEL"):
                print(line, flush=True)
            else:
                path = ROOT / where
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("a", encoding="utf-8") as f:
                    f.write(line + "\n")
    except Exception as e:  # a full disk must not cost her the answer
        log.error("Trace not saved (%s)", type(e).__name__)
