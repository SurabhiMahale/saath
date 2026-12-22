"""Compare ways of searching on the test questions. Run: python -m eval.compare_search [--locked] [embedding models]

Recall@5: how often a right law is in the first five. MRR: how near the top the first right one is.
"""

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

from app.config import get_settings
from app.embeddings import embed_patiently, fingerprint, load_vectors, update_vectors
from app.ingest import load_corpus
from app.search import LawSearch


WAYS = [
    ("auto (used by the app)", "auto", 1.0),
    ("words", "words", 1.0),
    ("meaning", "meaning", 1.0),
    ("hybrid 1:1", "hybrid", 1.0),
    ("hybrid 2:1", "hybrid", 2.0),
    ("hybrid 3:1", "hybrid", 3.0),
    ("hybrid 5:1", "hybrid", 5.0),
]
SAVED = Path(__file__).resolve().parent.parent / "data" / "raw"


def question_vectors(texts: list[str], model: str) -> dict:
    """Question vectors, saved so repeat runs are free and give the same result."""
    path = SAVED / f"questions-{model}-{get_settings().embedding_size}-{fingerprint(chr(10).join(texts))}.npy"
    if not path.exists():
        SAVED.mkdir(parents=True, exist_ok=True)
        np.save(path, embed_patiently(texts, model))
    return dict(zip(texts, np.load(path)))


def main() -> None:
    names = [a for a in sys.argv[1:] if a != "--locked"]
    name = "locked_questions.json" if "--locked" in sys.argv else "search_questions.json"
    questions = json.loads((Path(__file__).parent / name).read_text(encoding="utf-8"))
    corpus = load_corpus()
    known = {r.doc_id for r in [*corpus.provisions, *corpus.precedents]}
    assert all(set(q["expected"]) <= known for q in questions), "a question expects a law we don't have"
    kinds = {k: [q for q in questions if q["kind"] == k] for k in sorted({q["kind"] for q in questions}, reverse=True)}
    print(f"{'recall@5 / MRR':<34}" + "".join(f"{f'{k} ({len(v)})':>16}" for k, v in kinds.items()))
    for model in names or [get_settings().model_embedding]:
        update_vectors(corpus, model)
        ready = question_vectors([q["question"] for q in questions], model)
        engine = LawSearch(corpus, load_vectors(corpus, model), embed_query=lambda texts: [ready[t] for t in texts])
        for label, mode, weight in WAYS:
            line, missed = f"{label + ' / ' + model[-13:]:<34}", []
            for group in kinds.values():
                ranks = []
                for q in group:
                    on = date.fromisoformat(q["on"])
                    found = engine.search(q["question"], on, limit=20, mode=mode, meaning_weight=weight)
                    ids = [c.source.doc_id for c in found]
                    ranks.append(next((i for i, d in enumerate(ids, 1) if d in q["expected"]), 0))
                    if not 1 <= ranks[-1] <= 5:
                        missed.append(f"      missed: {q['question']}  (got {', '.join(ids[:3])})")
                recall = sum(1 <= r <= 5 for r in ranks) / len(ranks)
                line += f"{f'{recall:.0%} / {sum(1 / r for r in ranks if r) / len(ranks):.2f}':>16}"
            print("\n".join([line, *(missed if mode != "words" else [])]))


if __name__ == "__main__":
    main()
