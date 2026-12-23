"""The daily AI spending limit. No API key needed."""

from datetime import date
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app.main as api
from app import trace
from app.budget import UNKNOWN, Budget, budget
from app.config import get_settings

DAY = date(2026, 12, 23)


def test_the_limit_stops_ai_until_the_next_day():
    b = Budget()
    b.add(get_settings().daily_ai_dollars - 0.01, today=DAY)
    assert b.left(DAY)
    b.add(0.01, today=DAY)
    assert not b.left(DAY)
    assert b.left(date(2026, 12, 24))


def test_calls_we_cannot_price_still_count():
    b = Budget()
    b.add(None, unknown_calls=2, today=DAY)
    assert b._spent == pytest.approx(3 * UNKNOWN)


def test_each_answer_adds_its_cost():
    with trace.recording("plan", "test"):
        trace.call("gemini-3.5-flash-lite", 1.0, SimpleNamespace(prompt_tokens=1_000_000, total_tokens=1_000_000))
        trace.call("gemini-3.1-flash-lite", 15.0, error="APITimeoutError")
    assert budget._spent == pytest.approx(0.30 + UNKNOWN)


def test_over_the_limit_she_still_gets_a_plan_without_ai(monkeypatch):
    used = []

    class Fake:
        def respond(self, *args, use_ai, **kwargs):
            used.append(use_ai)
            raise RuntimeError  # only the choice matters here

    monkeypatch.setattr(api, "limiter", api.Limiter())
    monkeypatch.setattr(api, "services", lambda: (Fake(), Fake()))
    client = TestClient(api.app, raise_server_exceptions=False)
    for _ in range(2):
        client.post("/api/chat", json={"message": "hi"})
        client.post("/api/followup", json={"story": "x", "message": "hi"})
        budget.add(100)
    assert used == [True, True, False, False]


def test_a_real_offline_plan_is_given_over_the_limit(monkeypatch):
    budget.add(100)
    monkeypatch.setattr(api, "limiter", api.Limiter())
    r = TestClient(api.app).post("/api/chat", json={"message": "My husband hits me"})
    last = r.text.strip().splitlines()[-1]
    assert '"offline": true' in last and '"number": "181"' in last
