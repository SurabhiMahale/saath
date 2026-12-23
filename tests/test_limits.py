"""Time limits must come from the checked table, never from the model."""

from datetime import date

import pytest

from app.guardrails.limits import dates, lengths, limits, remove_unproven, unproven
from tests.helpers import TODAY, about, plan, step, verdict

THREE = (3, "months")


@pytest.mark.parametrize("text, expected", [
    ("You must complain within three months of the last incident.", THREE),
    ("You have 90 days to appeal.", (90, "days")),
    ("You only have 7 days.", (7, "days")),
    ("The time limit is 3 years.", (36, "months")),
    ("The deadline for this is one year.", (12, "months")),
    ("File the complaint in 60 days.", (60, "days")),
    ("Appeal within a period of thirty days.", (30, "days")),
    ("There is a 6-month limit.", (6, "months")),
    ("Two weeks from the order, it is final.", (14, "days")),
    ("Report it no later than 48 hours.", (48, "hours")),
    ("Aap 3 mahine ke andar shikayat kar sakti hain.", THREE),
    ("Teen mahine ke bhitar shikayat karein.", THREE),
    ("आप तीन महीने के भीतर शिकायत कर सकती हैं।", THREE),
    ("आप ९० दिन के अंदर अपील कर सकती हैं।", (90, "days")),
    ("इसकी समय सीमा 3 साल है।", (36, "months")),
])  # fmt: skip
def test_limits_are_found(text, expected):
    assert limits(text) == {expected}


@pytest.mark.parametrize("text", [
    "He has hit you for three years.",
    "The punishment can be up to three years in prison.",
    "This has gone on for 6 months, and you deserve help.",
    "Save messages from the last two weeks.",
    "Someone under 18 years is a child.",
    "Woh 3 saal se maar raha hai.",
    "वह तीन साल से मार रहा है।",
    "Call 112 or 181 at any time, 24 hours a day.",
    "You may have a claim under section 3.",
])
def test_other_lengths_of_time_are_left_alone(text):
    assert limits(text) == set()


def test_dates_are_read_in_many_forms():
    day = date(2027, 3, 12)
    for text in ("12 March 2027", "March 12, 2027", "2027-03-12", "12/03/2027", "12th March, 2027", "12 मार्च 2027"):
        assert dates(text) == {day}, text


def test_only_proven_limits_and_dates_pass():
    good = "You can complain within 3 months. The last day is about 12 March 2027."
    assert unproven(good, {THREE}, [date(2027, 3, 12)], TODAY) == []
    assert unproven(good, set(), [], TODAY) == ["3 months", "12 March 2027"]
    assert unproven("For incidents before 1 July 2024, the older law applies.", set(), [], TODAY) == []
    assert unproven("The deadline was 5 April 2025.", set(), [], TODAY) == ["05 April 2025"]


def test_only_the_wrong_sentence_is_removed():
    text = "You can go to the police. You must report within 7 days. Take a copy of the FIR."
    assert remove_unproven(text, set(), [], TODAY) == ("You can go to the police. Take a copy of the FIR.", ["7 days"])
    assert remove_unproven("Nothing\nwrong here.", set(), [], TODAY) == ("Nothing\nwrong here.", [])


def test_the_table_agrees_with_its_quotes():
    assert lengths("within a period of three months from the date") == {THREE}


def test_plan_loses_invented_limits_but_keeps_the_step(build):
    steps = plan(
        step(text="Ask a Magistrate for protection. You must do this within 15 days."),
        step(text="You have 10 days."),
        summary="The law may protect you. The deadline is 5 April 2027.",
    )
    bot, _ = build(about(), fits=(verdict(missing=None),), plans=[steps])
    r = bot.respond("My husband hits me", today=TODAY)
    answer = r.result.answer
    assert answer.summary == "The law may protect you."
    assert [s.description for s in answer.action_plan] == ["Ask a Magistrate for protection."]
    assert r.trace.limits_removed == 3


def test_reasons_beside_the_laws_are_checked_too(build):
    v = verdict().model_copy(update={"reason": "It covers violence at home. Apply within 60 days."})
    r = build(about(), fits=(v,))[0].respond("My husband hits me", today=TODAY)
    assert r.result.answer.citations[0].why_it_applies == "It covers violence at home."
