"""Answer tests with a fake model, so they need no API key."""

import time
from threading import Event
from types import SimpleNamespace

import httpx
import pytest
from openai import AuthenticationError, InternalServerError, RateLimitError
from pydantic import BaseModel

from app import llm
from app.ingest import load_corpus
from app.rag_baseline import Result, show
from app.schema import ActionStep, Citation, Domain, FinalAnswer, Phase, ReplyLanguage, RetrievedContext
from tests.helpers import TODAY, about, verdict


class Reply(BaseModel):
    text: str


def http_error(kind, status):
    return kind("x", response=httpx.Response(status, request=httpx.Request("POST", "https://x")), body=None)


@pytest.fixture
def fake_models(monkeypatch):
    """Give each model a result or an error. Returns the list of models that were called."""

    def setup(behaviour):
        called = []

        def parse(model, **_):
            called.append(model)
            if callable(behaviour[model]):
                behaviour[model]()
                raise http_error(InternalServerError, 503)
            if isinstance(behaviour[model], Exception):
                raise behaviour[model]
            message = SimpleNamespace(parsed=behaviour[model])
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse)))
        monkeypatch.setattr(llm, "build_client", lambda **_: client)
        monkeypatch.setattr(llm, "_resting", {})
        settings = SimpleNamespace(model_primary="main", model_backups=["b1", "b2"], llm_rest_seconds=60, llm_total_seconds=30, llm_pause_seconds=0, llm_slow_seconds=0.05)
        monkeypatch.setattr(llm, "get_settings", lambda: settings)
        return called

    return setup


def test_model_over_its_limit_is_replaced_then_skipped(fake_models):
    called = fake_models({"main": http_error(RateLimitError, 429), "b1": Reply(text="hi")})
    assert llm.ask(Reply, "s", "u") == (Reply(text="hi"), "b1")
    llm.ask(Reply, "s", "u")
    assert called == ["main", "b1", "b1"]


def test_short_busy_errors_are_tried_again(fake_models):
    busy = http_error(InternalServerError, 503)
    behaviour = {"main": busy, "b1": busy, "b2": busy}
    called = fake_models(behaviour)
    llm.time.sleep, sleep = (lambda _: behaviour.update(main=Reply(text="hi"))), llm.time.sleep
    try:
        assert llm.ask(Reply, "s", "u")[1] == "main"
    finally:
        llm.time.sleep = sleep
    assert called == ["main", "b1", "b2", "main"]


def test_slow_model_is_overtaken_by_the_next(fake_models):
    release = Event()
    called = fake_models({"main": lambda: release.wait(5), "b1": Reply(text="hi")})
    start = time.monotonic()
    assert llm.ask(Reply, "s", "u")[1] == "b1" and time.monotonic() - start < 2
    assert llm.ask(Reply, "s", "u")[1] == "b1"  # the slow model is not tried first again
    assert called == ["main", "b1", "b1"]
    release.set()


def test_resting_model_is_used_when_the_others_hang_or_fail(fake_models):
    release = Event()
    limit = http_error(RateLimitError, 429)
    fake_models({"main": Reply(text="hi"), "b1": lambda: release.wait(5), "b2": limit})
    llm._resting["main"] = time.monotonic() + 60
    start = time.monotonic()
    assert llm.ask(Reply, "s", "u")[1] == "main" and time.monotonic() - start < 2
    release.set()


def test_wrong_key_stops_at_once(fake_models):
    called = fake_models({"main": http_error(AuthenticationError, 401)})
    with pytest.raises(llm.LLMError):
        llm.ask(Reply, "s", "u")
    assert called == ["main"]


def test_all_models_failing_gives_one_clear_error(fake_models):
    busy = http_error(InternalServerError, 503)
    fake_models({"main": busy, "b1": busy, "b2": busy})
    with pytest.raises(llm.LLMError):
        llm.ask(Reply, "s", "u")


def test_invented_citations_are_spotted():
    law = next(p for p in load_corpus().provisions if p.doc_id == "bns_2023_s78")
    step = ActionStep(
        step_number=1, phase=Phase.POLICE, title="t", description="d", authority="a", source_ids=["made_up_step"]
    )
    cites = [Citation(source_id="bns_2023_s78", why_it_applies="x"), Citation(source_id="made_up", why_it_applies="x")]
    reply = FinalAnswer(
        reply_language=ReplyLanguage.ENGLISH, summary="s", domain=Domain.GENERAL, action_plan=[step], citations=cites
    )
    result = Result(reply, [RetrievedContext(source=law)], "m")
    assert result.unknown_ids == {"made_up", "made_up_step"}
    assert "UNKNOWN LAW: made_up" in show(result)


# --- Laws that belong together ---------------------------------------------


@pytest.mark.parametrize("law, companion, language, words", [
    ("bns_2023_s124", "bnss_2023_s397", "english", "free of cost"),
    ("bns_2023_s64", "bnss_2023_s397", "hindi", "मुफ़्त"),
    ("posh_2013_s3", "posh_2013_s9", "hinglish", "shikayat"),
])  # fmt: skip
def test_a_companion_law_is_added_even_if_the_ai_missed_it(build, law, companion, language, words):
    bot, _ = build(about(language=language), fits=(verdict(law),))
    cited = {c.source_id: c for c in bot.respond("story", today=TODAY).result.answer.citations}
    assert words in cited[companion].why_it_applies and cited[companion].missing_fact is None


def test_companions_are_not_added_twice_or_to_other_laws(build):
    def cited(*laws):
        r = build(about(), fits=[verdict(i) for i in laws])[0].respond("story", today=TODAY)
        return [c.source_id for c in r.result.answer.citations]

    assert cited("posh_2013_s3", "posh_2013_s9") == ["posh_2013_s3", "posh_2013_s9"]
    assert cited("dv_2005_s3") == ["dv_2005_s3"]


def test_a_companion_is_only_as_certain_as_its_law(build):
    from app.applicability import Fit, add_companions
    from app.rules import load_rules

    corpus = load_corpus()
    laws = {p.doc_id: p for p in corpus.provisions}
    kept = [(RetrievedContext(source=laws["posh_2013_s3"]), verdict("posh_2013_s3", "maybe", "it happened at work"))]
    added = add_companions(kept, load_rules(corpus).companions, laws, ReplyLanguage.OTHER)[-1][1]
    assert (added.source_id, added.fit, added.missing_fact) == ("posh_2013_s9", Fit.MAYBE, "it happened at work")
