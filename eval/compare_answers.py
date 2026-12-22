"""Plain Gemini against Gemini with our laws, same model. Run: python -m eval.compare_answers

Checks only whether the right section is named and no citation is invented. It doesn't judge advice quality.
"""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from app.ingest import load_corpus
from app.llm import LLMError, ask
from app.rag_baseline import answer
from app.search import LawSearch

MODEL = "gemini-3.1-flash-lite"
PICK = [3, 5, 7, 11, 14, 21, 22]  # 7 questions, 14 calls: the free limit is 15 a minute
HERE = Path(__file__).parent


class Law(BaseModel):
    act: str
    section: str


class PlainAnswer(BaseModel):
    answer: str
    laws: list[Law]


ACT_WORDS = {"dv": "domestic violence", "dowry": "dowry prohibition", "posh": "workplace", "bns": "nyaya", "bnss": "nagarik",
             "ipc": "penal", "crpc": "criminal procedure", "legal": "legal services", "pocso": "children from sexual"}


def names_it(laws: list[Law], doc_id: str) -> bool:
    act, section = doc_id.split("_")[0], doc_id.rsplit("_s", 1)[-1].lower()
    return any(
        (ACT_WORDS.get(act, act) in x.act.lower() or re.search(rf"\b{act}\b", x.act.lower()))
        and section in re.findall(r"\d+[a-z]?", x.section.lower().replace("-", ""))
        for x in laws
    )


def main() -> None:
    questions = json.loads((HERE / "search_questions.json").read_text(encoding="utf-8"))
    engine = LawSearch(load_corpus())

    def run(job):
        kind, q = job
        start = time.time()
        try:
            if kind == "plain":
                system = "You help women in India understand their legal options. List every law you rely on."
                reply, model = ask(PlainAnswer, system, f"Date of incident: {q['on']}\n{q['question']}", MODEL)
                right, invented = any(names_it(reply.laws, d) for d in q["expected"]), None
                detail = [f"{x.act} s.{x.section}" for x in reply.laws]
            else:
                r = answer(engine, q["question"], date.fromisoformat(q["on"]), MODEL)
                detail, model = [c.source_id for c in r.answer.citations], r.model
                right, invented = bool(set(detail) & set(q["expected"])), len(r.unknown_ids)
        except LLMError as e:
            return kind, q, None, None, str(e), 0.0, ""
        return kind, q, right, invented, detail, time.time() - start, model

    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(run, [(k, questions[i]) for i in PICK for k in ("plain", "with laws")]))
    for kind, q, right, invented, detail, seconds, model in rows:
        print(f"{kind:<10}{'failed' if right is None else 'right' if right else 'MISSED':<8}{seconds:4.1f}s {model[7:]:<16}{q['question'][:45]:<46}{detail}")
    for kind in ("plain", "with laws"):
        done = [r for r in rows if r[0] == kind and r[2] is not None]
        line = f"{kind}: right law named in {sum(r[2] for r in done)} of {len(done)}"
        print(line + (f"; invented citations: {sum(r[3] for r in done)}" if kind != "plain" else ""))


if __name__ == "__main__":
    main()
