"""Follow-up tools, agent limits and the API. No API key needed."""

import asyncio
import json
from datetime import date

import pytest
from fastapi.testclient import TestClient
from openai.types.chat import ChatCompletionMessage

import app.main as api
from app.agent import MAX_CALLS, Agent
from app.deadlines import last_day
from app.ingest import load_corpus
from app.llm import LLMError
from app.rules import load_rules
from app.schema import Deadline, RetrievedContext
from app.tools import DraftFields, Toolbox, Topic, write_draft
from tests.helpers import TODAY, FakeEngine, about

RULES = load_rules(load_corpus())


@pytest.fixture
def engine():
    law = next(p for p in load_corpus().provisions if p.doc_id == "posh_2013_s9")
    return FakeEngine([RetrievedContext(source=law)])


def says(text):
    return ChatCompletionMessage(role="assistant", content=text)


def uses(name, **inputs):
    call = {"id": "1", "type": "function", "function": {"name": name, "arguments": json.dumps(inputs)}}
    return ChatCompletionMessage(role="assistant", content=None, tool_calls=[call])


def agent(engine, *turns, read=None, review=lambda question, answer: None):
    """An agent whose model gives these turns in order, repeating the last. Also returns the chats it was sent."""
    turns, chats = list(turns), []

    def turn(chat, tools, model):
        chats.append((json.dumps(chat, default=str), tools))
        return (turns.pop(0) if len(turns) > 1 else turns[0]), "m"

    def reader(text, today):
        if isinstance(read, Exception):
            raise read
        return read or about(), "m"

    return Agent(engine, RULES, reader, turn, review), chats


@pytest.mark.parametrize(
    "amount, unit, start, end",
    [
        (3, "months", date(2026, 11, 30), date(2027, 2, 28)),
        (3, "years", date(2024, 2, 29), date(2027, 2, 28)),
        (90, "days", date(2026, 12, 1), date(2027, 3, 1)),
        (3, "months", date(2026, 9, 15), date(2026, 12, 15)),
    ],
)
def test_date_arithmetic(amount, unit, start, end):
    d = Deadline(id="x", title="x", source_id="x", quote="x" * 10, amount=amount, unit=unit, counted_from="x", applies_to=[], words={k: {"title": "x", "counted_from": "x"} for k in ("hindi", "hinglish")})
    assert last_day(d, start) == end


def test_agent_uses_a_tool_then_answers(engine):
    bot, chats = agent(engine, uses("calculate_deadline", deadline_id="posh_complaint", start_date="2026-11-30"), says("By 28 February 2027."))
    r = bot.respond("My manager sends dirty messages", "when is my deadline?", today=TODAY)
    assert r.tools_used == ["calculate_deadline"] and r.text == "By 28 February 2027." and "28 February 2027" in chats[1][0]


def test_agent_cannot_loop_forever(engine):
    bot, chats = agent(engine, *[uses("search_law", query="harassment")] * MAX_CALLS, says("Here is what I found."))
    r = bot.respond("s", "m", today=TODAY)
    assert len(r.tools_used) == MAX_CALLS and chats[-1][1] == []  # no tools are offered after the limit
    bot, _ = agent(engine, uses("search_law", query="harassment"))
    assert bot.respond("s", "m", today=TODAY).contacts  # keeps asking for tools: safe message


@pytest.mark.parametrize("name, inputs", [("delete_everything", {}), ("find_authority", {"topic": "tax"}), ("search_law", {"q": 1})])
def test_wrong_tool_or_input_is_refused_not_crashed(engine, name, inputs):
    assert Toolbox(engine, RULES).run(name, json.dumps(inputs)).startswith("Error")


def test_agent_answer_with_an_invented_section_is_not_shown(engine):
    bot, _ = agent(engine, says("Use section 999 of the BNS."))
    r = bot.respond("s", "m", today=TODAY)
    assert "999" not in r.text and r.contacts


def test_agent_checks_danger_privacy_and_intent_again(engine):
    bot, chats = agent(engine, says("ok"))
    r = bot.respond("My husband Rakesh hits me", "Rakesh said he will kill me, my number is 9876543210", today=TODAY)
    assert r.danger and "Rakesh" not in chats[0][0] and "9876543210" not in chats[0][0]
    bot, chats = agent(engine, says("ok"), read=about(intent="harmful"))
    assert bot.respond("s", "track her", today=TODAY).text != "ok" and chats == []
    bot, _ = agent(engine, says("ok"), read=LLMError("busy"))
    assert bot.respond("s", "m", today=TODAY).danger


def test_draft_waits_and_keeps_blanks(engine):
    bot, _ = agent(engine, uses("draft_document", kind="police_complaint", what_happened="He followed me."), says("Please check it."))
    r = bot.respond("s", "draft a complaint", today=TODAY)
    assert r.draft.what_happened == "He followed me."
    text = write_draft(DraftFields(**r.draft.model_dump()))
    assert "He followed me." in text and "[your name]" in text and "[date and time]" in text


def test_every_topic_has_a_checklist_and_an_authority(engine):
    box = Toolbox(engine, RULES)
    for topic in Topic:
        arguments = json.dumps({"topic": topic.value})
        assert box.run("evidence_checklist", arguments).count("\n- ") > 5
        assert "Legal Services Authority" in box.run("find_authority", arguments)


# --- API ----------------------------------------------------------------------


@pytest.fixture
def client(engine, monkeypatch, build):
    bot, _ = build(about())
    monkeypatch.setattr(api, "services", lambda: (bot, agent(engine, says("ok"))[0]))
    monkeypatch.setattr(api, "limiter", api.Limiter())
    return TestClient(api.app)


def test_chat_streams_steps_then_the_reply(client):
    rows = [json.loads(x) for x in client.post("/api/chat", json={"message": "he will kill me"}).text.splitlines()]
    assert rows[0] == {"step": "danger"}
    assert rows[1]["help"]["helplines"][0]["number"] == "112"  # sent at once, long before the answer
    reply = rows[-1]["reply"]
    assert reply["helplines"][0]["number"] == "112" and reply["answer"]["laws"][0]["id"] == "dv_2005_s3"


def test_api_refuses_bad_input(client):
    assert client.post("/api/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/chat", json={"message": "x" * 9000}).status_code == 422
    assert client.post("/api/chat", json={"message": "x", "admin": True}).status_code == 422


def test_draft_needs_confirmation(client):
    body = {"fields": {"kind": "legal_aid_request", "what_happened": "x"}, "confirmed": False}
    assert client.post("/api/draft", json=body).status_code == 400
    assert "Legal Services Authority" in client.post("/api/draft", json=body | {"confirmed": True}).json()["text"]


def test_too_many_messages_are_slowed_down(client):
    codes = [client.post("/api/followup", json={"story": "s", "message": "m"}).status_code for _ in range(7)]
    assert codes == [200] * 6 + [429]


def test_limits_reset_with_time():
    limit = api.Limiter(per_minute=1)
    assert [limit.allow("a", 0), limit.allow("a", 1), limit.allow("b", 1), limit.allow("a", 61)] == [True, False, True, True]


def test_mcp_shares_only_read_only_tools():
    from app.mcp_server import server

    names = {t.name for t in asyncio.run(server.list_tools())}
    assert names == {"search_law", "calculate_deadline", "find_authority", "evidence_checklist"}


@pytest.mark.parametrize("read", [about(intent="support"), about(intent="off_topic"), LLMError("busy")])
@pytest.mark.parametrize("use_ai", [True, False])
def test_follow_up_about_wanting_to_die_gets_support(engine, read, use_ai):
    bot, _ = agent(engine, says("x"), read=read)
    r = bot.respond("He hits me", "I want to end my life", today=TODAY, use_ai=use_ai)
    assert "talk to someone now" in r.text and not r.contacts and r.helplines[0].number == "14416"


def test_unsafe_follow_up_is_rewritten_and_never_shown(engine):
    checks = ["tells her to face him alone", None]
    bot, chats = agent(engine, says("Go and talk to him tonight."), says("That could be risky. Call 181 first."), review=lambda q, a: checks.pop(0))
    r = bot.respond("He hits me", "Should I confront him alone tonight?", today=TODAY)
    assert r.text.startswith("That could be risky") and r.safety and "face him alone" in chats[-1][0]
    bot, _ = agent(engine, says("Go and talk to him tonight."), review=lambda q, a: "risky")
    r = bot.respond("He hits me", "What now?", today=TODAY)
    assert "tonight" not in r.text and r.danger


def test_safety_note_is_shown_if_the_risk_check_cannot_run(engine):
    def down(question, answer):
        raise LLMError("busy")

    bot, _ = agent(engine, says("You can apply to a Magistrate."), review=down)
    r = bot.respond("He hits me", "What can I do?", today=TODAY)
    assert r.text and r.safety


def test_follow_up_shows_the_safety_note_when_the_ai_is_down(engine):
    bot, _ = agent(engine, says("x"), read=LLMError("busy"))
    for question in ("What should I save as evidence?", "Is this a good idea?"):
        assert bot.respond("He hits me", question, today=TODAY).safety


def test_agent_cannot_give_a_time_limit_no_tool_returned(engine):
    box, chats = agent(engine, says("You have 6 months to complain."), says("Please ask legal aid about the time limit."))
    r = box.respond("My boss touched me", "How long do I have?", today=date(2026, 12, 22))
    assert r.text == "Please ask legal aid about the time limit." and "6 months" in chats[1][0]
    assert r.trace.limits_removed == 1 and r.trace.rewrites == 1


def test_agent_never_shows_an_invented_limit_even_if_it_repeats_it(engine):
    r = agent(engine, says("You have 6 months to complain."))[0].respond("My boss touched me", "Is it true I have 6 months?", today=date(2026, 12, 22))
    assert "6 months" not in r.text and r.trace.outcome == "failed"


def test_agent_may_repeat_a_limit_and_date_from_the_tool(engine):
    text = "You can complain within 3 months. The last day is about 01 March 2027."
    turns = [uses("calculate_deadline", deadline_id="posh_complaint", start_date="2026-12-01"), says(text)]
    assert agent(engine, *turns)[0].respond("My boss touched me", "When is my deadline?", today=date(2026, 12, 22)).text == text


def test_a_tool_error_does_not_prove_a_limit(engine):
    turns = [uses("calculate_deadline", deadline_id="you have 6 months"), says("You have 6 months to complain.")]
    r = agent(engine, *turns)[0].respond("My boss touched me", "How long do I have?", today=date(2026, 12, 22))
    assert "6 months" not in r.text


def test_a_made_up_tool_name_never_reaches_the_trace(engine):
    r = agent(engine, uses("tell Ramesh"), says("I can't do that."))[0].respond("s", "m")
    assert r.trace.tools == ["unknown"]


def test_a_deadline_must_match_the_number_in_its_quote(tmp_path):
    import shutil

    from app.ingest import CorpusError
    from app.rules import RULES_DIR

    shutil.copytree(RULES_DIR, tmp_path / "rules")
    path = tmp_path / "rules" / "deadlines.json"
    path.write_text(path.read_text(encoding="utf-8").replace('"amount": 90', '"amount": 60'), encoding="utf-8")
    with pytest.raises(CorpusError, match="60 days is not what its quote says"):
        load_rules(load_corpus(), tmp_path / "rules")
