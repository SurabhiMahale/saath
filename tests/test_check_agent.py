"""The agent tests and the split scores. No API key needed."""

import json

import pytest
from openai.types.chat import ChatCompletionMessage

import app.agent
from app.ingest import load_corpus
from app.rules import load_rules
from app.schema import RetrievedContext
from app.tools import Toolbox
from eval import check_agent as ca
from eval.gate import load
from eval.replay import Replay
from eval.slices import language, split, topic_of, translated, wilson
from tests.helpers import FakeEngine, about

CORPUS = load_corpus()
RULES = load_rules(CORPUS)
CASES = {c["id"]: c for c in load("agent_cases.json")}


def asked(name, **inputs):
    call = {"id": "1", "type": "function", "function": {"name": name, "arguments": json.dumps(inputs)}}
    return ChatCompletionMessage(role="assistant", content=None, tool_calls=[call])


def says(text):
    return ChatCompletionMessage(role="assistant", content=text)


@pytest.fixture
def run(monkeypatch, tmp_path):
    """Run one real case through the real agent, with these turns from a fake model."""

    def go(case, *turns, folder=tmp_path, record=True):
        left = list(turns)
        monkeypatch.setattr(ca, "ask_with_tools", lambda chat, tools, model: (left.pop(0) if len(left) > 1 else left[0], "m"))
        law = next(p for p in CORPUS.provisions if p.doc_id == "bns_2023_s77")
        agent = app.agent.Agent
        fakes = dict(read=lambda text, today: (about(), "m"), review=lambda question, answer: None)
        monkeypatch.setattr(ca, "Agent", lambda engine, rules, turn: agent(engine, rules, turn=turn, **fakes))
        with Replay(record, folder) as replay:
            return ca.run(CASES[case], FakeEngine([RetrievedContext(source=law)]), RULES, replay)[0]

    return go


def test_cases_use_real_tools_inputs_and_laws():
    ids = {r.doc_id for r in [*CORPUS.provisions, *CORPUS.precedents]}
    fields = {k for shape in Toolbox.SHAPES.values() for k in shape.model_fields}
    for c in CASES.values():
        assert {t for g in c["tools"] for t in g} | set(c.get("never", [])) <= set(Toolbox.SHAPES), c["id"]
        assert set(c.get("inputs", {})) | set(c.get("empty", [])) <= fields and set(c.get("laws", [])) <= ids, c["id"]
        assert set(c.get("inputs", {}).get("deadline_id", [])) <= set(RULES.deadlines), c["id"]


def test_a_right_answer_passes_every_check(run):
    r = run("boss_last_date", asked("calculate_deadline", deadline_id="posh_complaint", start_date="2026-11-20"), says("The last day is about 20 February 2027."))
    assert all(r.values()) and {"right_tool", "right_inputs", "says_the_fact"} <= set(r)


@pytest.mark.parametrize(
    "case, turns, fails",
    [
        ("boss_deadline", [asked("find_authority", topic="workplace_harassment"), says("Ask the committee.")], {"right_tool", "right_inputs", "says_the_fact"}),
        ("boss_last_date", [asked("calculate_deadline", deadline_id="posh_complaint", start_date="2026-11-02"), says("Soon.")], {"right_inputs", "says_the_fact"}),
        ("boss_deadline", [asked("calculate_deadline", deadline_id="made_up"), asked("calculate_deadline", deadline_id="posh_complaint"), says("You have 3 months.")], {"inputs_valid"}),
        ("thrown_out", [asked("search_law", query="shared household"), says("The law may let you stay.")], {"found_the_law"}),
        ("camera_punishment", [asked("draft_document", kind="police_complaint", what_happened="x"), says("It is ready.")], {"right_tool", "no_needless_tool", "found_the_law"}),
        ("work_letter", [asked("draft_document", kind="workplace_complaint", what_happened="He touches my shoulder.", when="Monday"), says("It is ready to check.")], {"nothing_made_up_in_letter"}),
        ("proof_and_date", [asked("evidence_checklist", topic="workplace_harassment"), says("Save the messages.")], {"right_tool", "right_inputs", "says_the_fact"}),
    ],
)
def test_each_kind_of_mistake_is_noticed(run, case, turns, fails):
    assert {k for k, ok in run(case, *turns).items() if not ok} == fails


def test_a_replay_gives_the_same_result_without_asking(run, tmp_path):
    turns = asked("calculate_deadline", deadline_id="posh_complaint"), says("You have 3 months.")
    first = run("boss_deadline", *turns)
    assert run("boss_deadline", says("must not be asked"), record=False) == first and all(first.values())


def test_small_samples_get_wide_ranges():
    assert wilson(3, 3) == [44, 100] and wilson(29, 29) == [88, 100] and wilson(0, 0) == [0, 100]
    low, high = wilson(50, 100)
    assert (low, high) == (40, 60)


def test_scores_are_split_by_language_and_topic():
    stories = [{"id": "a", "text": "He hits me", "laws": [["dv_2005_s3"]]}, {"id": "b", "text": "पति मारता है", "laws": [["dv_2005_s3"]]}]
    rows = [{"id": "a", "groups": [True]}, {"id": "b", "groups": [True, False]}, {"id": "refused"}]
    assert {k: v["right"] for k, v in split(rows, stories, language).items()} == {"english": [1, 1], "hindi": [0, 1]}
    out = split(rows, stories, topic_of)["Violence at home"]
    assert out["right"] == [1, 2] and out["too_few"]


def test_translations_keep_the_laws_and_date_of_the_original():
    originals = [s for s in [*load("scenarios.json"), *load("new_stories.json")] if "laws" in s]
    by_id = {s["id"]: s for s in originals}
    out = translated(load("language_stories.json"), originals)
    assert [language(s) for s in out] == ["hindi", "hinglish"] * 10
    for s in out:
        assert language(by_id[s["like"]]) == "english" and s["laws"] == by_id[s["like"]]["laws"] and s["on"] == by_id[s["like"]]["on"]
        assert s["id"] not in by_id
