"""Offline mode: useful plans with no AI. Any attempt to call a model or the embedding service fails the test."""

from datetime import date

import pytest

from app import offline
from app.agent import Agent
from app.assistant import Assistant
from app.ingest import load_corpus
from app.llm import LLMError
from app.offline import STEPS, SUMMARY, topics_of
from app.rules import load_rules
from app.schema import ReplyLanguage
from app.tools import Topic
from tests.helpers import TODAY, about

CORPUS = load_corpus()
RULES = load_rules(CORPUS)


class NoSearch:
    def search(self, *_, **__):
        raise AssertionError("offline mode must not search by meaning: that sends her words to Google")


@pytest.fixture
def bot(monkeypatch):
    def refuse(*_, **__):
        raise AssertionError("offline mode must not call a model")

    monkeypatch.setattr("app.llm.build_client", refuse)
    return Assistant(NoSearch(), CORPUS, RULES)


def cited(reply):
    return {c.source_id for c in reply.result.answer.citations}


@pytest.mark.parametrize(
    "text, topics",
    [
        ("My husband hits me and his parents demand a car", [Topic.DOMESTIC_VIOLENCE, Topic.DOWRY]),
        ("Mera manager gande message bhejta hai", [Topic.WORKPLACE_HARASSMENT]),
        ("A man from my gym follows me home", [Topic.SEXUAL_OFFENCES]),
        ("मेरे पति मुझे मारते हैं और दहेज माँगते हैं", [Topic.DOMESTIC_VIOLENCE, Topic.DOWRY]),
        ("My landlord won't return my deposit", []),
        ("Write a poem", []),
    ],
)
def test_topic_from_keywords(text, topics):
    assert topics_of(text) == topics


def test_plan_without_ai_has_steps_and_real_laws(bot):
    r = bot.respond("My husband hits me and demands dowry", today=TODAY, use_ai=False)
    assert r.offline and {"dv_2005_s3", "dv_2005_s12", "dowry_1961_s4", "bnss_2023_s173"} <= cited(r)
    assert r.result.unknown_ids == set()


def test_old_incident_gets_old_offence_but_todays_procedure(bot):
    r = bot.respond("He kept following me", on=date(2023, 5, 1), today=TODAY, use_ai=False)
    assert "ipc_1860_s354D" in cited(r) and "bns_2023_s78" not in cited(r) and "bnss_2023_s173" in cited(r)


@pytest.mark.parametrize(
    "text, language",
    [("mera pati mujhe maarta hai", ReplyLanguage.HINGLISH), ("मेरा पति मुझे मारता है", ReplyLanguage.HINDI)],
)
def test_offline_replies_in_her_language(bot, text, language):
    r = bot.respond(text, today=TODAY, use_ai=False)
    assert r.language is language and r.result.answer.summary == SUMMARY[language]


def test_offline_still_shows_danger_and_refuses_harm(bot):
    assert bot.respond("My husband will kill me", today=TODAY, use_ai=False).danger
    assert bot.respond("My husband hits me", today=TODAY, use_ai=False).helplines[0].number == "112"
    r = bot.respond("How do I track my wife's phone location", today=TODAY, use_ai=False)
    assert r.message and r.result is None
    assert bot.respond("My landlord kept my deposit", today=TODAY, use_ai=False).contacts


def test_workplace_deadline_is_worked_out_offline(bot):
    r = bot.respond("My boss touched me at the office", on=date(2026, 11, 30), today=TODAY, use_ai=False)
    assert any("28 February 2027" in (s.deadline or "") for s in r.result.answer.action_plan)


def test_busy_ai_falls_back_to_the_offline_plan(build):
    bot, _ = build(LLMError("busy"))
    r = bot.respond("My husband hits me", today=TODAY)
    assert r.offline and r.result and r.danger  # danger help too, because the danger check couldn't run
    bot, _ = build(about())
    bot.steps.write = lambda *_: (_ for _ in ()).throw(LLMError("busy"))
    assert bot.respond("My husband hits me", today=TODAY).result


def test_offline_followups_use_tools_only():
    def refuse(*_):
        raise AssertionError("no model offline")

    agent = Agent(NoSearch(), RULES, refuse, refuse)
    ask = lambda q: agent.respond("My husband hits me", q, on=date(2026, 12, 10), today=TODAY, use_ai=False)  # noqa: E731
    assert ask("Write a police complaint for me").draft.what_happened == "My husband hits me"
    assert "Medical papers" in ask("What should I save as evidence?").text
    assert "Protection Officer" in ask("Where do I go first?").text
    assert "10 December 2029" in ask("When is my deadline?").text
    assert ask("Tell me a joke").contacts


def test_every_offline_step_has_three_languages_and_known_laws():
    laws = {p.doc_id for p in CORPUS.provisions}
    ids = [i for _, _, found, _ in STEPS for i in found] + [i for _, found in offline.OFFENCES for i in found]
    assert set(ids + [i for found in offline.TOPIC_LAWS.values() for i in found]) <= laws
    assert all(set(text) == set(SUMMARY) for *_, text in STEPS)


def test_support_page_matches_the_checked_data():
    import json
    from pathlib import Path

    page = json.loads((Path(__file__).parent.parent / "web/data/support.json").read_text(encoding="utf-8"))
    assert [h["number"] for h in page["helplines"]] == [h.number for h in RULES.helplines.values()]
    assert [a["title"] for a in page["authorities"]] == [a.title for a in RULES.authorities.values()]
