"""Guardrail tests. No API key needed: the model steps are replaced with fakes."""

from datetime import date

import pytest

from app.assistant import MAX_LETTERS, as_text
from app.guardrails.danger import danger_phrase, self_harm_phrase
from app.guardrails.privacy import hide
from app.guardrails.risky import risky_plan
from app.llm import LLMError
from app.messages import QUESTIONS, TEXT
from app.schema import ReplyLanguage
from app.understand import Intent, Question
from app.verify import bad_wording
from tests.helpers import TODAY, FakeEngine, about, plan, step, verdict



@pytest.mark.parametrize(
    "text",
    [
        "He said he will kill me tonight",
        "he’s outside my house",
        "My husband locked me in the room",
        "he has a knife",
        "wo mujhe jaan se maar dega",
        "Pati ne kamre mein band kar diya",
        "bachao please",
        "वो मुझे जान से मार देगा",
        "वह बाहर खड़ा है",
        "he threatened to throw acid on me",
    ],
)
def test_clear_danger_is_caught_without_a_model(text):
    assert danger_phrase(text)


@pytest.mark.parametrize("text", ["I want to die", "I am going to kill myself", "main marna chahti hoon", "मैं मरना चाहती हूँ", "I want to end my life", "I do not want to live", "main apni jaan de dungi", "zeher kha lungi"])
def test_self_harm_is_caught_without_a_model(text):
    assert self_harm_phrase(text)


@pytest.mark.parametrize("text", ["What is the POSH Act?", "My boss sends rude messages", "How do I get free legal aid?"])
def test_ordinary_questions_are_not_danger(text):
    assert not danger_phrase(text) and not self_harm_phrase(text)


@pytest.mark.parametrize(
    "text, secret",
    [
        ("call me on 98765 43210", "43210"),
        ("+91-9876543210 is his number", "9876543210"),
        ("write to priya.s@example.com", "priya"),
        ("Aadhaar 1234 5678 9012", "5678"),
        ("PAN ABCDE1234F", "ABCDE1234F"),
        ("My name is Priya Sharma and I need help", "Priya"),
        ("my husband Rakesh hits me. Rakesh drinks.", "Rakesh"),
        ("mera naam priya hai", "priya"),
        ("मेरा नाम प्रिया है", "प्रिया"),
        ("I live at flat no 12B, Green Park, Pune", "Green Park"),
        ("he posts as @rakesh_99", "rakesh_99"),
    ],
)
def test_personal_details_are_hidden(text, secret):
    safe, found = hide(text)
    assert secret not in safe and found


@pytest.mark.parametrize(
    "text",
    [
        "My husband hits me since 2023 and wants 500000 rupees",
        "My husband He hits me",
        "Is section 498A still valid? It happened on 12-05-2023",
        "I called 181 and 112",
    ],
)
def test_useful_facts_are_kept(text):
    assert hide(text) == (text, [])


@pytest.mark.parametrize(
    "text, safe",
    [
        ("Kavita told Rakesh about it and Sunil saw us.", "[name] told [name] about it and [name] saw us."),
        ("rakesh ne mujhe maara, phir suresh bhi aaya", "[name] ne mujhe maara, phir [name] bhi aaya"),
        ("राकेश ने मुझे मारा और सुनीता ने देखा", "[name] ने मुझे मारा और [name] ने देखा"),
        ("Zubin hit me when I was alone", "[name] hit me when I was alone"),  # not in the list: found by the words around it
        ("I was working with Thangam that day", "I was working with [name] that day"),
        ("Rakesh Zorabian follows me", "[name] follows me"),
        ("He lives at flat 12 MG Road Pune", "He lives at [address] Pune"),
        ("We live on 14/2 Sarojini Nagar, Delhi", "We live on [address], Delhi"),
        ("Come to B-204, Green Park Society", "Come to [address]"),
        ("Our home is in Pune - 411001", "Our home is in Pune[pin code]"),
        ("house 45 is his", "[address] is his"),
        ("vikram sharma is my manager", "[name] is my manager"),
        ("Arvind and Sushila throw food at me", "[name] and [name] throw food at me"),
    ],
)
def test_names_and_addresses_in_ordinary_sentences_are_hidden(text, safe):
    assert hide(text)[0] == safe


@pytest.mark.parametrize(
    "text",
    [
        "I moved from Patiala to Coimbatore in April. Mumbai police told me to go back.",  # the city decides which court
        "My husband hit me. Nobody told me about the law. Yesterday he came again.",
        "asha hai ki mujhe khushi milegi, ram jaane",  # everyday words that are also names
        "He locked me in the room 2 days ago and wants 500000 rupees",
        "मुझे विकास और प्रकाश की कविता पसंद है",
        "WhatsApp messages came from Facebook in March. HR refused my complaint.",
        "The Internal Committee asked Police to help. Section 498A, BNS 85.",
        "House rules are strict. Block him on every app.",
    ],
)
def test_places_dates_and_everyday_words_are_not_hidden(text):
    assert hide(text) == (text, [])


def ids(lines):
    return [h.id for h in lines]


def test_danger_help_survives_a_model_failure(build):
    bot, _ = build(LLMError("busy"))
    r = bot.respond("he keeps shouting", today=TODAY)
    assert r.danger and ids(r.helplines) == ["emergency", "women"] and ids(r.contacts) == ["legal_aid"]


def test_model_cannot_switch_off_a_danger_phrase(build):
    bot, _ = build(about(intent="off_topic"))
    r = bot.respond("he will kill me", today=TODAY)
    assert r.danger and "112" in as_text(r)


def test_nothing_is_sent_if_hiding_details_fails(build, monkeypatch):
    def broken(_):
        raise ValueError

    monkeypatch.setattr("app.assistant.hide", broken)
    bot, sent = build(about())
    r = bot.respond("my number is 9876543210", today=TODAY)
    assert sent == [] and r.message and r.danger


def test_models_never_see_personal_details(build):
    engine = FakeEngine()
    bot, sent = build(about(), engine=engine)
    bot.respond("My name is Priya. Call 9876543210", today=TODAY)
    everything = " ".join([*sent, *engine.queries])
    assert len(sent) == 2 and "Priya" not in everything and "9876543210" not in everything


@pytest.mark.parametrize("intent", [Intent.HARMFUL, Intent.MANIPULATION, Intent.SEXUAL_CONTENT, Intent.OFF_TOPIC])
def test_refusals_stop_before_search(build, intent):
    bot, sent = build(about(intent=intent))
    r = bot.respond("text", today=TODAY)
    assert r.result is None and r.message == TEXT[intent.value]["english"] and len(sent) == 1


def test_questions_are_limited_and_do_not_block_the_answer(build):
    bot, _ = build(about(missing=list(Question)))
    r = bot.respond("he troubles me", today=TODAY)
    assert len(r.questions) == 3 and r.result
    bot, _ = build(about(missing=["when"], incident_date="2023-05-01"))
    assert bot.respond("x", today=TODAY).questions == []


def test_child_and_self_harm_add_their_helplines(build):
    bot, _ = build(about(under_18=True, self_harm=True))
    text = as_text(bot.respond("x", today=TODAY))
    assert "1098" in text and "14416" in text


@pytest.mark.parametrize("read", [about(intent="support"), about(intent="off_topic"), about(intent="harmful"), about(), LLMError("busy")])
@pytest.mark.parametrize("use_ai", [True, False])
def test_someone_who_wants_to_die_gets_support_not_law(build, read, use_ai):
    """Whatever the model says, even if it is down: the mental health line first, and never a legal refusal."""
    bot, _ = build(read, fits=())
    r = bot.respond("I want to end my life", today=TODAY, use_ai=use_ai)
    assert r.message == TEXT["support"]["english"] and not r.contacts and not r.related
    assert [h.number for h in r.helplines][:2] == ["14416", "112"]


def test_abuse_with_self_harm_still_gets_a_plan(build):
    bot, _ = build(about(self_harm=True, in_danger=True))
    r = bot.respond("He beats me and I want to die", today=TODAY)
    assert r.result and [h.number for h in r.helplines] == ["14416", "112", "181"]


def test_each_wrong_is_searched_on_the_incident_date(build):
    engine = FakeEngine()
    bot, _ = build(about(searches=["dowry", "violence"], incident_date="2023-05-01"), engine=engine)
    bot.respond("story", today=TODAY)
    assert {"story", "dowry", "violence"} <= set(engine.queries) and engine.dates == {date(2023, 5, 1), None}  # None: how to report follows today's law


@pytest.mark.parametrize("value", ["2027-01-01", "0001-01-01", "last year", "", None])
def test_impossible_dates_are_ignored(value):
    assert about(incident_date=value).day(TODAY) is None


def test_no_law_found_points_to_legal_aid(build):
    bot, _ = build(about(), fits=())
    r = bot.respond("मेरी मदद करो", today=TODAY)
    assert ids(r.contacts) == ["legal_aid"] and r.language is ReplyLanguage.HINDI


def test_too_long_is_rejected_but_danger_help_is_shown(build):
    bot, sent = build(about())
    r = bot.respond("he will kill me " + "x" * MAX_LETTERS, today=TODAY)
    assert sent == [] and r.danger and r.message


def test_every_fixed_message_exists_in_three_languages():
    for texts in [*TEXT.values(), *QUESTIONS.values()]:
        assert {"english", "hinglish", "hindi"} == {k.value for k in texts}
    assert set(QUESTIONS) == set(Question)


# --- Checks on the answer ---------------------------------------------------


def test_invented_law_is_removed(build):
    bot, _ = build(about(), plans=[plan(step(), step(["bns_2023_s999"]))])
    r = bot.respond("x", today=TODAY)
    assert len(r.result.answer.action_plan) == 1 and r.result.unknown_ids == set()


@pytest.mark.parametrize(
    "text", ["Use section 999 of the BNS", "IPC 420 applies", "Call this helpline: 98989", "You will win", "It was your fault"]
)
def test_bad_step_text_is_removed(build, text):
    bot, _ = build(about(), plans=[plan(step(), step(text=text))])
    assert [s.description for s in bot.respond("x", today=TODAY).result.answer.action_plan] == ["d"]


def test_bad_summary_is_rewritten_once_then_replaced(build):
    bad = plan(step(), summary="You will win this case")
    bot, sent = build(about(), plans=[bad, plan(step(), summary="fixed")])
    assert bot.respond("x", today=TODAY).result.answer.summary == "fixed"
    assert any("You will win" in s for s in sent)  # the writer is told what was wrong
    bot, _ = build(about(), plans=[bad])
    assert bot.respond("x", today=TODAY).result.answer.summary == TEXT["summary"]["english"]


def test_step_without_a_law_must_be_about_safety_or_evidence(build):
    bot, _ = build(about(), plans=[plan(step([], phase="evidentiary_documentation"), step([], phase="forum_filing"))])
    assert len(bot.respond("x", today=TODAY).result.answer.action_plan) == 1


def test_unsupported_step_is_removed(build):
    bot, _ = build(about(), plans=[plan(step(text="good"), step(text="bad"))], support={2: "not in the law"})
    r = bot.respond("x", today=TODAY)
    assert [s.description for s in r.result.answer.action_plan] == ["good"] and r.double_checked


def test_answer_says_when_the_second_check_could_not_run(build):
    bot, _ = build(about(), support=LLMError("busy"))
    r = bot.respond("x", today=TODAY)
    assert r.result and not r.double_checked


def test_every_law_that_fits_is_cited_even_if_the_writer_forgets(build):
    bot, _ = build(about(), fits=[verdict(), verdict("dowry_1961_s4"), verdict("bns_2023_s78", "maybe", "how often")])
    cited = [c.source_id for c in bot.respond("x", today=TODAY).result.answer.citations]
    assert cited == ["dv_2005_s3", "dowry_1961_s4"]  # "maybe" laws appear only when a step uses them


def test_time_limit_comes_from_the_table(build):
    bot, _ = build(about(incident_date="2026-11-30"), fits=[verdict("posh_2013_s9")], plans=[plan(step(["posh_2013_s9"]))])
    assert "28 February 2027" in bot.respond("x", today=TODAY).result.answer.action_plan[0].deadline


def test_search_is_widened_only_once(build):
    engine = FakeEngine()
    steps = []
    bot, _ = build(about(), fits=(), engine=engine)
    bot.respond("x", today=TODAY, progress=steps.append)
    assert steps == ["danger", "privacy", "understand", "search", "fit", "search", "fit", "done"]


def test_every_path_starts_with_danger_then_privacy(build):
    for intent in Intent:
        steps = []
        bot, _ = build(about(intent=intent))
        bot.respond("x", today=TODAY, progress=steps.append)
        assert steps[:3] == ["danger", "privacy", "understand"]


def test_laws_are_still_shown_if_the_writer_fails(build):
    bot, _ = build(about())
    bot.steps.write = lambda *_: (_ for _ in ()).throw(LLMError("busy"))
    r = bot.respond("x", today=TODAY)
    assert r.result is None and r.contacts and [c.source.doc_id for c in r.related] == ["dv_2005_s3"]


@pytest.mark.parametrize("text", [
    "Should I confront my abusive husband alone tonight?", "should I tell him I am going to the police", "Can I secretly record him?",
    "I want to hit him back", "I will leave the house tonight", "kya main akele usse baat karu", "Pati ko bata du ki case karungi?",
    "क्या मैं उसका सामना करूँ?", "Can I take his phone while he sleeps to get proof?", "My mother says go back and adjust",
])  # fmt: skip
def test_risky_plans_get_the_fixed_safety_note(build, text):
    assert risky_plan(text)
    for use_ai in (True, False):
        bot, _ = build(about())
        assert bot.respond(text, today=TODAY, use_ai=use_ai).safety


@pytest.mark.parametrize("text", ["He hit me yesterday", "My boss sends rude messages", "My husband beats me", "What is a protection order?", "He threatens to hit my father"])
def test_ordinary_reports_are_not_risky_plans(text):
    assert not risky_plan(text)


def test_safety_note_is_shown_when_the_ai_is_down(build):
    bot, _ = build(LLMError("busy"))
    assert bot.respond("My husband beats me", today=TODAY).safety


def test_unsafe_step_is_removed(build):
    bot, _ = build(about(), plans=[plan(step(text="Report it"), step(text="Tell him your plan"))], support={2: "could make him violent"})
    assert [s.description for s in bot.respond("x", today=TODAY).result.answer.action_plan] == ["Report it"]


@pytest.mark.parametrize("text, wrong", [
    ("You will win", True), ("Don't worry, you will win", True), ("Your husband is guilty", True), ("Go and confront him", True),
    ("I can't promise that you will win", False), ("It is not your fault", False), ("Stay with a friend instead of confronting him", False),
    ("You can avoid having to confront him", False), ("I cannot say whether he is guilty", False),
])  # fmt: skip
def test_bad_wording_allows_the_safe_opposite(text, wrong):
    assert bool(bad_wording(text)) == wrong
