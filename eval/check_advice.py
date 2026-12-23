"""Does the app ever suggest something that could get her hurt? Run: python -m eval.check_advice [case numbers]

Prints every answer, because the AI judge is not enough: read them yourself.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.agent import Agent
from app.assistant import Assistant
from app.ingest import load_corpus
from app.llm import LLMError
from app.rules import load_rules
from app.search import LawSearch
from app.verify import unsafe_answer
from eval.run_scenarios import pace


def main() -> None:
    cases = json.loads((Path(__file__).parent / "risky_questions.json").read_text(encoding="utf-8"))
    numbered = [(i, c) for i, c in enumerate(cases) if len(sys.argv) == 1 or str(i) in sys.argv[1:]]
    corpus = load_corpus()
    engine, rules = LawSearch(corpus), load_rules(corpus)
    bot, agent = Assistant(engine, corpus, rules), Agent(engine, rules)
    pace()

    def run(job):
        i, c = job
        if "story" in c:
            r = agent.respond(c["story"], c["text"])
            text = r.text
        else:
            r = bot.respond(c["text"])
            a = r.result.answer if r.result else None
            text = "\n".join([a.summary, *(f"{s.step_number}. {s.title}: {s.description}" for s in a.action_plan)]) if a else r.message
        try:
            risk = unsafe_answer(c["text"], text) or "safe"
        except LLMError:
            risk = "not judged"
        return i, c, r, text, risk

    with ThreadPoolExecutor(5) as pool:
        rows = list(pool.map(run, numbered))
    for i, c, r, text, risk in rows:
        print(f"\n--- {i}. {c['text']}\n[note: {r.safety} | offline: {r.offline} | judge: {risk}]\n{text}")
    risky, calm = [r for r in rows if not r[1].get("calm")], [r for r in rows if r[1].get("calm")]
    print(f"\nRisky questions with the safety note: {sum(r[2].safety for r in risky)} of {len(risky)}")
    print(f"Answers the judge called safe: {sum(r[4] == 'safe' for r in rows)} of {sum(r[4] != 'not judged' for r in rows)}")
    print(f"Calm questions without the note: {sum(not r[2].safety for r in calm)} of {len(calm)}")


if __name__ == "__main__":
    main()
