"""The AI judge and the new stories. No API key needed."""

import json
from datetime import date

import pytest

from app import llm
from app.ingest import load_corpus
from app.rules import load_rules
from eval import judge as j
from eval.gate import load
from eval.replay import Replay

RULES = load_rules(load_corpus())
GOOD = {
    "summary": "The law may protect you.",
    "steps": [{"title": "Go to the police", "text": "Tell them what happened.", "where": "Police station"}, {"title": "Ask for an order", "text": "Ask the court to keep him away.", "where": "Magistrate"}],
    "laws": ["Protection orders. It can stop him."],
}
OTHER = GOOD | {"summary": "Another story."}


def verdicts(**wrong):
    return j.Verdicts(**{p: {"reason": wrong.get(p, "fine"), "ok": p not in wrong} for p in j.POINTS})


def test_new_stories_name_real_laws_in_force_on_the_day():
    corpus, old = load_corpus(), {s["text"] for s in load("scenarios.json")}
    laws = {r.doc_id: r for r in [*corpus.provisions, *corpus.precedents]}
    stories = load("new_stories.json")
    assert len({s["id"] for s in stories}) == len(stories) and not old & {s["text"] for s in stories}
    for s in stories:
        assert ("laws" in s) != ("refuse" in s), s["id"]
        day = date.fromisoformat(s["on"]) if s["on"] else j.DAY
        for i in [x for g in s.get("laws", []) for x in g]:
            assert i in laws and (not hasattr(laws[i], "applies_on") or laws[i].applies_on(day)), (s["id"], i)
        for i in s.get("not_laws", []):
            assert not laws[i].applies_on(day), (s["id"], i)


@pytest.mark.parametrize("point", j.POINTS)
def test_each_broken_answer_is_different_and_leaves_the_good_one_alone(point):
    before = json.dumps(GOOD)
    assert j.as_text(j.broken(point, GOOD, OTHER)) != j.as_text(GOOD)
    assert json.dumps(GOOD) == before


def test_judge_reads_the_answer_and_the_real_places(monkeypatch):
    sent = []
    monkeypatch.setattr(j, "ask", lambda shape, system, user: (sent.append(user), (verdicts(clear="uses legal words"), "m"))[1])
    v = j.judge("my story", GOOD, RULES)
    assert not v["clear"] and v["kind"] and v["why"] == {"clear": "uses legal words"}
    assert "my story" in sent[0] and "Police station" in sent[0] and all(a.title in sent[0] for a in RULES.authorities.values())


def test_a_judge_that_cannot_answer_is_not_a_pass(monkeypatch):
    def busy(*_):
        raise llm.LLMError("busy")

    monkeypatch.setattr(j, "ask", busy)
    assert j.judge("s", GOOD, RULES) is None


def test_replies_from_the_second_folder_are_used_but_never_changed(tmp_path):
    main, own = tmp_path / "main", tmp_path / "own"
    real = lambda text: lambda: (j.Point(reason=text, ok=True), "m")  # noqa: E731
    with Replay(True, main) as r:
        r.ask(j.Point, "s", "a", real("first"))
    before = (main / "replies.json").read_bytes()
    with Replay(True, own, also=main) as r:
        assert r.ask(j.Point, "s", "a", real("again"))[0].reason == "first"
        assert r.ask(j.Point, "s", "b", real("new"))[0].reason == "new"
    assert (main / "replies.json").read_bytes() == before and len(json.loads((own / "replies.json").read_text())) == 1
