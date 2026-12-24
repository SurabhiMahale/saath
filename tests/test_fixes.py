"""Problems found by running stories the app had never seen (24 December 2026). Each one must stay fixed."""

from datetime import date
from types import SimpleNamespace

import pytest

from app import llm
from app.assistant import SEPARATE_WRONGS
from app.llm import LLMError
from app.offline import about_child
from app.rules import load_rules
from app.schema import ReplyLanguage
from app.tools import Toolbox
from tests.helpers import TODAY, FakeEngine, about, plan, step, verdict
from tests.test_agent_api import agent, says, uses
from tests.test_answer import Reply, fake_models  # noqa: F401

CHILD = "I am 15. My cousin shows me dirty videos and makes me touch him."


def lines(r):
    return [h.id for h in r.helplines]


def test_a_blocked_message_goes_to_the_next_model_and_is_not_repeated(fake_models, monkeypatch):  # noqa: F811
    blocked = AttributeError("'NoneType' object has no attribute 'tool_calls'")  # what the library raises
    called = fake_models({"main": blocked, "b1": Reply(text="hi"), "b2": blocked})
    assert llm.ask(Reply, "s", "u")[1] == "b1"
    called = fake_models({"main": blocked, "b1": blocked, "b2": blocked})
    with pytest.raises(LLMError):
        llm.ask(Reply, "s", "u")
    assert called == ["main", "b1", "b2"]


def test_a_child_gets_a_plan_and_childline_when_every_model_refuses(build):
    r = build(LLMError("empty or refused answer"))[0].respond(CHILD, today=TODAY)
    assert r.offline and "child" in lines(r) and "emergency" in lines(r)
    assert any("1098" in s.description and s.source_ids == ["pocso_2012_s19"] for s in r.result.answer.action_plan)


def test_childline_is_shown_even_after_a_crash(build):
    r = build(RuntimeError("bug"))[0].respond(CHILD, today=TODAY)
    assert r.failed and "child" in lines(r)


def test_childline_is_shown_even_if_the_ai_misses_her_age(build):
    assert "child" in lines(build(about(under_18=False))[0].respond(CHILD, today=TODAY))


@pytest.mark.parametrize("text, child", [
    ("My daughter is 11. Her coach grabbed her", True), ("मेरी बेटी 12 साल की है", True), ("I'm in class 8", True), ("a 7-year-old girl", True),
    ("He has hit me for 5 years", False), ("I am 5 months pregnant", False), ("मेरी शादी को 10 साल हो गए", False), ("I am 25", False),
])  # fmt: skip
def test_age_words(text, child):
    assert about_child(text) == child


@pytest.mark.parametrize("language, word", [("english", "Childline"), ("hindi", "चाइल्डलाइन")])
def test_reporting_the_abuse_of_a_child_is_never_left_out(build, language, word):
    medical = plan(step(["bnss_2023_s397"], phase="immediate_action"))
    r = build(about(language=language, under_18=True), fits=(verdict("pocso_2012_s19"), verdict("bnss_2023_s397")), plans=[medical])[0].respond("s", today=TODAY)
    steps = r.result.answer.action_plan
    assert [s.source_ids for s in steps] == [["bnss_2023_s397"], ["pocso_2012_s19"]] and word in steps[1].description
    own = plan(step(["pocso_2012_s19"]))
    assert len(build(about(under_18=True), fits=(verdict("pocso_2012_s19"),), plans=[own])[0].respond("s", today=TODAY).result.answer.action_plan) == 1


def test_too_late_in_hindi_gets_the_time_limit_in_hindi(build):
    fits = (verdict("posh_2013_s3"), verdict("posh_2013_s9", "maybe", "कारण"))
    ask = lambda text: build(about(language="hindi"), fits=fits, plans=[plan(step(["posh_2013_s3"]))])[0].respond(text, date(2026, 7, 10), TODAY).result.answer  # noqa: E731
    late = ask("क्या अब देर हो गई है?")
    assert "posh_2013_s9" in {c.source_id for c in late.citations}
    assert [s.deadline for s in late.action_plan if s.deadline] == ["आखिरी घटना से 3 महीने (लगभग 10 अक्टूबर 2026)। अगर किसी वजह से पहले शिकायत नहीं हो पाई, तो समिति तीन महीने तक और दे सकती है।"]
    assert not any(s.deadline for s in ask("मैनेजर मुझे छूता है").action_plan)  # only when she asks about time


@pytest.mark.parametrize("text, law", [
    ("My in-laws locked me in the store room", "bns_2023_s127"), ("मुझे घर में बंद कर देते हैं", "bns_2023_s127"),
    ("usne kaha jaan se maar dunga", "bns_2023_s351"), ("He will kill me one day", "bns_2023_s351"),
    ("He locked me out of the house", None), ("My phone is locked", None), ("My skill is cooking", None),
])  # fmt: skip
def test_a_separate_crime_reaches_the_fit_check(build, text, law):
    bot, seen = build(about())[0], []
    fit = bot.steps.fit
    bot.steps.fit = lambda m, on, laws, lang: seen.extend(c.source.doc_id for c in laws) or fit(m, on, laws, lang)
    bot.respond(text, today=TODAY)
    assert seen == ([law] if law else [])


def test_an_old_threat_gets_the_old_law(build):
    bot, seen = build(about())[0], []
    fit = bot.steps.fit
    bot.steps.fit = lambda m, on, laws, lang: seen.extend(c.source.doc_id for c in laws) or fit(m, on, laws, lang)
    bot.respond("he threatened me", date(2022, 5, 1), TODAY)
    assert seen == ["ipc_1860_s503", "ipc_1860_s506"]
    assert {i for _, ids in SEPARATE_WRONGS for i in ids} <= set(bot.laws)


def test_the_date_from_the_calendar_reaches_the_deadline(corpus):
    box = lambda on: Toolbox(FakeEngine(), load_rules(corpus), on)  # noqa: E731
    assert "01 March 2027" in box(date(2026, 12, 1)).run("calculate_deadline", '{"deadline_id": "posh_complaint"}')
    # The date of the incident is not the date of an order.
    order = box(date(2026, 12, 1)).run("calculate_deadline", '{"deadline_id": "dv_appeal"}')
    assert "2027" not in order
    given = Toolbox(FakeEngine(), load_rules(corpus), given=[date(2026, 12, 10)]).run("calculate_deadline", '{"deadline_id": "dv_appeal"}')
    assert "If that was on 10 December 2026, the last day is about 09 January 2027" in given


def test_every_time_limit_reads_well_in_each_language(corpus):
    from app.deadlines import describe

    for d in load_rules(corpus).deadlines.values():
        hindi, hinglish = describe(d, language=ReplyLanguage.HINDI), describe(d, language=ReplyLanguage.HINGLISH)
        assert f"{d.amount} " in hindi and f"{d.amount} " in hinglish and " months" not in hindi + hinglish


@pytest.mark.parametrize("language, added", [
    ("english", "Counted from 01 December 2026, the last day is about 01 March 2027."),
    ("hindi", "1 दिसंबर 2026 से गिनें तो आखिरी दिन लगभग 1 मार्च 2027 है।"),
])  # fmt: skip
def test_the_last_day_is_added_if_the_ai_leaves_it_out(corpus, language, added):
    turns = [uses("calculate_deadline", deadline_id="posh_complaint"), says("You have 3 months from the last incident.")]
    bot, _ = agent(FakeEngine(), *turns, read=about(language=language))
    assert bot.respond("My manager touches me", "When is my deadline?", date(2026, 12, 1), TODAY).text == f"You have 3 months from the last incident. {added}"
