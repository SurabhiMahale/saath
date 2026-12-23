"""Fakes shared by the tests."""

from datetime import date

from app.applicability import Verdict
from app.planner import Plan, PlanStep
from app.understand import Understanding

TODAY = date(2026, 12, 22)


def about(**changes) -> Understanding:
    base = dict(
        language="english", intent="legal_help", in_danger=False, self_harm=False, risky_plan=False, under_18=False,
        incident_date=None, missing=[], searches=[],
    )  # fmt: skip
    return Understanding(**(base | changes))


class FakeEngine:
    def __init__(self, laws=()):
        self.laws, self.queries, self.dates = list(laws), [], set()

    def search(self, query, on=None, limit=5, domains=None):
        self.queries.append(query)
        self.dates.add(on)
        return self.laws


def verdict(source_id="dv_2005_s3", fit="yes", missing=None):
    return Verdict(source_id=source_id, fit=fit, reason="r", missing_fact=missing)


def plan(*steps, summary="s"):
    return Plan(summary=summary, steps=list(steps))


def step(ids=("dv_2005_s3",), text="d", phase="police_administrative"):
    return PlanStep(phase=phase, title="t", description=text, authority="a", source_ids=list(ids))
