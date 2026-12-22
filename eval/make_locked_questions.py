"""Have Gemini write test questions, so the wording isn't ours. Run: python -m eval.make_locked_questions
If Gemini is busy, finished batches are kept; run it again for the rest.

For each law, the model sees the law and writes what a person in that situation might type. The law is then
the expected answer. Use this set only to measure, never to tune.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel

from app.ingest import load_corpus
from app.llm import LLMError, ask

OUT = Path(__file__).parent / "locked_questions.json"
STYLES = [
    "short and upset, with small spelling mistakes",
    "Hinglish (Hindi in English letters)",
    "a friend or relative asking on her behalf",
    "long, with details that don't matter mixed in",
]
# Laws a person could describe from experience. Definitions, penalties for officials and similar are left out.
LAWS = """dv_2005_s3 dv_2005_s17 dv_2005_s18 dv_2005_s19 dv_2005_s20 dv_2005_s21 dv_2005_s31 dowry_1961_s3 dowry_1961_s4
dowry_1961_s6 bns_2023_s80 bns_2023_s85 bns_2023_s63 bns_2023_s69 bns_2023_s72 bns_2023_s74 bns_2023_s75 bns_2023_s76
bns_2023_s77 bns_2023_s78 bns_2023_s79 bns_2023_s124 bns_2023_s127 bns_2023_s351 posh_2013_s9 posh_2013_s6
posh_2013_s12 posh_2013_s16 posh_2013_s19 bnss_2023_s173 bnss_2023_s184 bnss_2023_s397 legal_aid_1987_s12
pocso_2012_s19 ipc_1860_s498A ipc_1860_s354D""".split()


BATCH = 12  # the free tier limits requests, so ask for many questions in each


class Question(BaseModel):
    law_id: str
    question: str


class Questions(BaseModel):
    questions: list[Question]


def main() -> None:
    rows = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
    done = {r["expected"][0] for r in rows}
    todo = [i for i in LAWS if i not in done]  # existing questions are never replaced
    laws = {p.doc_id: p for p in load_corpus().provisions}

    def write(ids: list[str]) -> list[dict]:
        tasks = []
        for doc_id in ids:
            law = laws[doc_id]
            when = " Say that it happened in March 2023." if law.repealed_on else ""
            style = STYLES[LAWS.index(doc_id) % len(STYLES)]
            tasks.append(f"law_id: {doc_id}\nSTYLE: {style}.{when}\nLAW: {law.title}\n{law.text[:2500]}")
        prompt = (
            "For each law below, write one message that an ordinary person in India might type into a legal help "
            "website, in a situation where that law matters. Follow the style given. Describe the situation in "
            "everyday words. Don't name any Act or section, and don't copy the law's wording. Keep it non-graphic. "
            "Invent no real names. Make each message clearly different.\n\n" + "\n\n---\n\n".join(tasks)
        )
        reply, _ = ask(Questions, "You write realistic test messages.", prompt, model="gemini-3.1-flash-lite", timeout=25)
        found = {q.law_id: q.question for q in reply.questions}
        if set(found) != set(ids):
            raise ValueError(f"wrong set of questions returned: {set(ids) ^ set(found)}")
        return [
            {
                "question": found[i],
                "on": "2023-03-15" if laws[i].repealed_on else "2026-12-01",
                "expected": [i],
                "kind": "story",
            }
            for i in ids
        ]

    with ThreadPoolExecutor(3) as pool:
        for job in [pool.submit(write, todo[i : i + BATCH]) for i in range(0, len(todo), BATCH)]:
            try:
                rows += job.result()
            except (LLMError, ValueError) as e:
                print(f"One batch failed: {e}")
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)} of {len(LAWS)} questions ready")


if __name__ == "__main__":
    main()
