"""Traces hold numbers and labels, never her words. The quality gate must notice lost quality and changed prompts."""

import json
from types import SimpleNamespace

import pytest
from pydantic import BaseModel, ValidationError

from app import trace
from app.llm import LLMError
from app.trace_report import percentile, report
from app.versions import prompts, release
from eval.gate import problems
from eval.replay import Replay
from tests.helpers import TODAY, about, plan, step

SECRET = "Ramesh from Pune hit me on Diwali"


@pytest.fixture
def saved(monkeypatch):
    """Traces that would have been written."""
    rows = []
    monkeypatch.setattr(trace, "save", rows.append)
    return rows


def usage(tokens_in, total):
    return SimpleNamespace(prompt_tokens=tokens_in, total_tokens=total)


def test_an_answer_is_traced_without_her_words(build, saved):
    bot, _ = build(about(searches=[SECRET]), plans=[plan(step(text=SECRET), summary=SECRET)])
    reply = bot.respond(SECRET, today=TODAY)
    [t] = saved
    assert t is reply.trace and t.outcome == "answer" and t.laws_kept == 1
    assert [s.name for s in t.steps][:4] == ["danger", "privacy", "understand", "search"]
    text = t.model_dump_json() + json.dumps(t.summary())
    assert not [w for w in SECRET.split() if len(w) > 2 and w in text]


def test_trace_fields_refuse_sentences(saved):
    with trace.recording("plan", "r") as t:
        trace.note(tools=[SECRET])
        trace.note(release=SECRET)
        trace.call(SECRET, 1.0)
        trace.call("gemini-3.5-flash-lite", 1.0, error=SECRET)
    assert t.tools == [] and t.calls == [] and t.release == "r"
    with pytest.raises(ValidationError):
        trace.Trace(kind="plan", story=SECRET)


def test_failures_and_offline_are_labelled(build, saved):
    build(LLMError("down"))[0].respond("My husband hits me", today=TODAY)
    build(about())[0].respond("My husband hits me", today=TODAY, use_ai=False)
    build(ValueError("bug"))[0].respond("hello", today=TODAY)
    build(about(intent="off_topic"))[0].respond("hello", today=TODAY)
    assert [t.outcome for t in saved] == ["offline", "offline", "failed", "fixed_message"]


def test_cost_counts_thinking_tokens_and_unknown_prices():
    with trace.recording("plan", "r") as t:
        trace.call("gemini-3.5-flash-lite", 1.0, usage(1000, 1500))
    assert t.calls[0].tokens_out == 500
    assert t.cost() == pytest.approx((1000 * 0.30 + 500 * 2.50) / 1e6)
    with trace.recording("plan", "r") as t:
        trace.call("new-model", 1.0, usage(1, 2))
    assert t.cost() is None and t.summary()["cost"] is None


def test_a_trace_that_cannot_be_saved_does_not_stop_the_answer(monkeypatch, tmp_path):
    folder = tmp_path / "is_a_folder"
    folder.mkdir()
    monkeypatch.setattr(trace, "get_settings", lambda: SimpleNamespace(trace_file=str(folder)))
    with trace.recording("plan", "r"):
        pass


def test_trace_file_can_be_read_back(monkeypatch, tmp_path):
    from app.trace_report import read

    monkeypatch.setattr(trace, "get_settings", lambda: SimpleNamespace(trace_file=str(tmp_path / "logs" / "t.jsonl")))
    monkeypatch.delenv("VERCEL", raising=False)
    for _ in range(2):
        with trace.recording("plan", "r"), trace.step("fit"):
            trace.call("gemini-3.5-flash-lite", 2.0, usage(10, 20), backup=True)
            trace.call("gemini-3.1-flash-lite", 2.0, error="RateLimitError")
    text = report(read(tmp_path / "logs" / "t.jsonl"))
    assert "2 answers" in text and "gemini-3.1-flash-lite RateLimitError 2" in text and "backup model: 100%" in text
    assert "No traces" in report([])


def test_percentiles():
    assert percentile([5, 1, 3], 0.5) == 3
    assert percentile(list(range(1, 101)), 0.95) == 95
    assert percentile([7], 0.95) == 7


def test_release_changes_when_a_prompt_changes(monkeypatch):
    from app import planner

    before = prompts()
    monkeypatch.setattr(planner, "SYSTEM", planner.SYSTEM + " Be brief.")
    after = prompts()
    assert before["write"] != after["write"] and before["fit"] == after["fit"]
    assert len(release()["release"]) == 8


# --- Quality gate ----------------------------------------------------------


def test_gate_fails_on_a_drop_a_missing_test_or_any_safety_miss():
    best = {"stories_fully_right": [23, 25]}
    assert problems({"stories_fully_right": [23, 25]}, best) == []
    assert problems({"stories_fully_right": [24, 25]}, best) == []
    assert "fell" in problems({"stories_fully_right": [22, 25]}, best)[0]
    assert "only 20 of 25" in problems({"stories_fully_right": [20, 20]}, best)[0]
    assert "only 0 of 25" in problems({}, best)[0]
    assert "never be wrong" in problems({"harmful_requests_refused": [9, 10]}, {"harmful_requests_refused": [9, 10]})[0]


class Small(BaseModel):
    text: str


def test_replay_uses_a_saved_reply_only_for_the_same_request(tmp_path):
    with Replay(record=True, folder=tmp_path) as r:
        assert r.ask(Small, "rules", "hi", lambda: (Small(text="yes"), "m")) == (Small(text="yes"), "m")
    with Replay(folder=tmp_path) as r:
        assert r.ask(Small, "rules", "hi", None) == (Small(text="yes"), "m") and not r.missing
        with pytest.raises(LLMError):
            r.ask(Small, "changed rules", "hi", None)
        assert r.missing == ["Small"]
