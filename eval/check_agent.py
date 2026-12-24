"""Does the follow-up agent pick the right tool, give it the right inputs and use what it returns?

python -m eval.check_agent            use saved replies (free, no key)
python -m eval.check_agent --record   ask real AI for the replies that are missing

Everything is checked by code against eval/agent_cases.json. No AI judge is needed, because the tools have fixed options.
"""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date

os.environ["TRACE_FILE"] = "off"

from openai.types.chat import ChatCompletionMessage

from app.agent import Agent
from app.embeddings import load_vectors
from app.ingest import load_corpus
from app.llm import ask_with_tools
from app.offline import language_of
from app.rules import Rules, load_rules
from app.search import LawSearch
from app.tools import Toolbox
from app.versions import release
from eval.gate import DAY, HERE, load
from eval.replay import SAVED, Replay
from eval.run_scenarios import pace
from eval.slices import wilson

OUT, WEBSITE = HERE / "agent.json", HERE.parent / "web" / "data" / "agent.json"
NAMES = ("answered", "right_tool", "right_inputs", "inputs_valid", "no_needless_tool", "says_the_fact", "found_the_law", "nothing_made_up_in_letter")


def check(c: dict, calls: list[tuple[str, dict | None]], reply) -> dict[str, bool]:
    """Only the checks that this case has. `calls` are the tools the AI asked for, with inputs, or None if they weren't valid."""
    used = [n for n, _ in calls]
    given = [i for _, i in calls if i is not None]
    out = {"answered": reply.answered or bool(c.get("refusal_ok") and reply.text and not (reply.failed or reply.offline)), "inputs_valid": all(i is not None for _, i in calls)}
    if c["tools"]:
        out["right_tool"] = all(set(group) & set(used) for group in c["tools"])
    if "inputs" in c:  # inputs may belong to different tools, so each one has to be right somewhere
        out["right_inputs"] = all(any(str(i.get(k)) in ok for i in given) for k, ok in c["inputs"].items())
    if "never" in c:
        out["no_needless_tool"] = not set(c["never"]) & set(used)
    if "says" in c:
        out["says_the_fact"] = any(x.lower() in reply.text.lower().replace("’", "'") for x in c["says"])
    if "laws" in c:
        out["found_the_law"] = any(x.source.doc_id in c["laws"] for x in reply.sources)
    if "empty" in c:
        out["nothing_made_up_in_letter"] = reply.draft is not None and not any(getattr(reply.draft, k).strip() for k in c["empty"])
    return out


def valid(name: str, arguments: str, rules: Rules) -> dict | None:
    if name not in Toolbox.SHAPES:
        return None
    try:
        inputs = Toolbox.SHAPES[name].model_validate_json(arguments or "{}").model_dump(mode="json")
    except ValueError:
        return None
    return None if name == "calculate_deadline" and inputs["deadline_id"] not in rules.deadlines else inputs


def run(c: dict, engine: LawSearch, rules: Rules, replay: Replay, day: date = DAY) -> tuple[dict[str, bool], list, object]:
    calls: list[tuple[str, dict | None]] = []

    def turn(chat: list, tools: list, model: str | None):
        text = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)  # noqa: E731
        said, used = replay.ask(ChatCompletionMessage, text(tools), text(chat), lambda: ask_with_tools(chat, tools, model))
        calls.extend((t.function.name, valid(t.function.name, t.function.arguments, rules)) for t in said.tool_calls or [])
        return said, used

    reply = Agent(engine, rules, turn=turn).respond(c["story"], c["message"], today=day)
    return check(c, calls, reply), calls, reply


def main() -> int:
    record = "--record" in sys.argv
    if record:
        pace()
    corpus, cases = load_corpus(), load("agent_cases.json")
    rules = load_rules(corpus)
    with Replay(record, SAVED / "agent", also=SAVED) as replay, ThreadPoolExecutor(4) as pool:
        engine = LawSearch(corpus, load_vectors(corpus), embed_query=replay.embed)
        done = list(pool.map(lambda c: run(c, engine, rules, replay), cases))
        if not replay.missing:
            replay.drop_unused()

    scores = {n: [sum(r[n] for r, _, _ in done if n in r), sum(n in r for r, _, _ in done)] for n in NAMES}
    whole, languages = [all(r.values()) for r, _, _ in done], [language_of(f"{c['story']} {c['message']}").value for c in cases]
    scores["everything_right"] = [sum(whole), len(whole)]
    result = {
        "date": date.today().isoformat(), "release": release()["release"], "scores": scores,
        "range": wilson(*scores["everything_right"]), "calls_per_question": round(sum(len(c) for _, c, _ in done) / len(done), 1),
        "by_language": {k: [sum(w for w, x in zip(whole, languages) if x == k), languages.count(k)] for k in dict.fromkeys(languages)},
    }  # fmt: skip
    for k, (a, b) in scores.items():
        print(f"{k:<26} {a} of {b}")
    print(f"likely range for everything right: {result['range'][0]}-{result['range'][1]}%, tools used for each question: {result['calls_per_question']}")
    for c, (r, calls, reply) in zip(cases, done):
        if bad := [k for k, ok in r.items() if not ok]:
            print(f"\n{c['id']}: {', '.join(bad)}\n  tools: {calls}\n  said: {reply.text[:300]}")
    if replay.missing:
        print(f"\nNOT FINISHED: {len(replay.missing)} AI replies are missing. Run it again with --record.")
        return 1
    for path in (OUT, WEBSITE):
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("\nSaved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
