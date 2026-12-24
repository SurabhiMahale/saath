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
        monkeypatch.setattr(llm, "_used_up", {})
        settings = SimpleNamespace(model_primary="main", model_backups=["b1", "b2"], llm_rest_seconds=60, llm_busy_rest_seconds=60, llm_total_seconds=30, llm_pause_seconds=0, llm_slow_seconds=0.05)
        monkeypatch.setattr(llm, "get_settings", lambda: settings)
        return called

    return setup


def test_model_over_its_limit_is_replaced_then_skipped(fake_models):
    called = fake_models({"main": http_error(RateLimitError, 429), "b1": Reply(text="hi")})
    assert llm.ask(Reply, "s", "u") == (Reply(text="hi"), "b1")
    llm.ask(Reply, "s", "u")
    assert called == ["main", "b1", "b1"]


def test_models_over_their_daily_limit_are_not_asked_again(fake_models):
    used_up = http_error(RateLimitError, 429)
    used_up.body = [{"error": {"details": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}, {"retryDelay": "51695s"}]}}]
    called = fake_models({"main": used_up, "b1": used_up, "b2": used_up})
    for _ in range(3):
        with pytest.raises(llm.LLMError):
            llm.ask(Reply, "s", "u")
    assert called == ["main", "b1", "b2"]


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


# --- Speed -----------------------------------------------------------------


def test_a_model_over_its_limit_gets_no_second_turn(fake_models):
    limit = http_error(RateLimitError, 429)
    called = fake_models({"main": limit, "b1": limit, "b2": limit})
    with pytest.raises(llm.LLMError):
        llm.ask(Reply, "s", "u")
    assert called == ["main", "b1", "b2"]


def test_the_next_step_starts_with_a_model_that_works(fake_models):
    called = fake_models({"main": http_error(InternalServerError, 503), "b1": Reply(text="hi")})
    llm.ask(Reply, "s", "u")
    llm.ask(Reply, "s", "u")
    assert called == ["main", "b1", "b1"]


def test_a_hung_model_does_not_hold_up_a_retry(fake_models):
    release, tries = Event(), []

    def busy_once():
        tries.append(1)

    behaviour = {"main": busy_once, "b1": lambda: release.wait(5), "b2": http_error(RateLimitError, 429)}
    fake_models(behaviour)
    llm.get_settings().llm_slow_seconds = 1.0
    start = time.monotonic()

    def fixed(name, seconds, usage, error, backup):
        if error == "InternalServerError":
            behaviour["main"] = Reply(text="hi")

    original, llm.trace.call = llm.trace.call, fixed
    try:
        assert llm.ask(Reply, "s", "u")[1] == "main"
    finally:
        llm.trace.call = original
        release.set()
    assert time.monotonic() - start < 1.6 and tries == [1]  # one wait for the slow model, not two


def test_an_overloaded_model_is_retried_while_another_one_hangs(fake_models):
    release, busy = Event(), http_error(InternalServerError, 503)
    behaviour = {"main": busy, "b1": lambda: release.wait(5), "b2": http_error(RateLimitError, 429)}
    called = fake_models(behaviour)
    llm.get_settings().llm_pause_seconds = 0.01
    failed = []

    def count(name, seconds, usage, error, backup):
        failed.append(name)
        if failed.count("main") == 5:  # more tries than the normal rounds give
            behaviour["main"] = Reply(text="hi")

    original, llm.trace.call = llm.trace.call, count
    start = time.monotonic()
    try:
        assert llm.ask(Reply, "s", "u")[1] == "main"
    finally:
        llm.trace.call = original
        release.set()
    assert time.monotonic() - start < 2 and called.count("main") == 6 and called.count("b2") == 1


def test_laws_are_sent_early_but_steps_only_after_the_check(build):
    seen = []
    bot, _ = build(about(risky_plan=True), fits=(verdict("dv_2005_s3"), verdict("dv_2005_s12", "maybe", "x")))
    reply = bot.respond("story", today=TODAY, progress=lambda name: seen.append(name),
                        on_laws=lambda r, kept: seen.append(([v.source_id for _, v in kept], r.safety)))  # fmt: skip
    at = seen.index((["dv_2005_s3"], True))
    assert seen[at - 1] == "fit" and "write" in seen[at:] and "check" in seen[at:]
    assert "dv_2005_s3" in {c.source_id for c in reply.result.answer.citations} and reply.trace.first_laws is not None


def test_early_reasons_are_checked_by_code(build):
    wrong = ("You must apply within 60 days.", "Call 99999 for help.", "It falls under section 9999.", "You will win this case.")
    for text in wrong:
        shown = []
        v = verdict().model_copy(update={"reason": text})
        build(about(), fits=(v,))[0].respond("story", today=TODAY, on_laws=lambda r, kept: shown.extend(kept))
        assert shown[0][1].reason == "", text
