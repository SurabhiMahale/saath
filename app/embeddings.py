"""Turn text into vectors with Gemini, and keep the corpus vectors in a file.

Run after changing the corpus: python -m app.embeddings
Only new or changed records are sent to Gemini.
"""

import hashlib
import sys
import time
from pathlib import Path

import numpy as np
from openai import RateLimitError

from app import trace
from app.config import get_settings
from app.ingest import Corpus, load_corpus
from app.llm import build_client
from app.schema import LegalPrecedent, LegalProvision

INDEX_DIR = Path(__file__).resolve().parent.parent / "data" / "index"
BATCH = 50


class EmbeddingError(Exception):
    """Vectors could not be created."""


def record_text(r: LegalProvision | LegalPrecedent) -> str:
    """The text we search on. Our own notes are left out."""
    if isinstance(r, LegalProvision):
        return f"{r.act_name}, section {r.section_number}: {r.title}\n{r.text}"
    return f"{r.title} ({r.court}): {r.topic}\n{r.text}"


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def embed(texts: list[str], model: str | None = None) -> np.ndarray:
    """One vector per text. Raises EmbeddingError if there is no key or the call fails."""
    s, client = get_settings(), build_client()
    if client is None:
        raise EmbeddingError("no API key")
    rows = []
    try:
        for i in range(0, len(texts), BATCH):
            began = time.monotonic()
            reply = client.embeddings.create(
                model=model or s.model_embedding, input=texts[i : i + BATCH], dimensions=s.embedding_size
            )
            trace.call(model or s.model_embedding, time.monotonic() - began, getattr(reply, "usage", None), kind="embedding")
            rows += [d.embedding for d in reply.data]
    except Exception as e:  # any provider problem has the same answer: search by words only
        raise EmbeddingError(type(e).__name__) from e
    if len(rows) != len(texts):
        raise EmbeddingError("wrong number of vectors")
    return np.array(rows, dtype=np.float32)


def embed_patiently(texts: list[str], model: str | None = None) -> np.ndarray:
    """For offline jobs only: wait and retry when the free limit (100 texts a minute) is reached."""
    for _ in range(2):
        try:
            return embed(texts, model)
        except EmbeddingError as e:
            if not isinstance(e.__cause__, RateLimitError):
                raise
            print("Free limit reached, waiting a minute...", file=sys.stderr)
            time.sleep(61)
    return embed(texts, model)


def index_file(model: str | None = None) -> Path:
    s = get_settings()
    # The model name is in the file name: vectors from two models must never be mixed.
    return INDEX_DIR / f"{model or s.model_embedding}-{s.embedding_size}.npz"


def load_vectors(corpus: Corpus, model: str | None = None) -> dict[str, np.ndarray]:
    """Saved vectors by doc_id, skipping any whose record has changed since."""
    path = index_file(model)
    if not path.exists():
        return {}
    with np.load(path) as saved:
        old = {i: (p, v) for i, p, v in zip(saved["ids"], saved["prints"], saved["vectors"])}
    found = {}
    for r in [*corpus.provisions, *corpus.precedents]:
        if r.doc_id in old and old[r.doc_id][0] == fingerprint(record_text(r)):
            found[r.doc_id] = old[r.doc_id][1]
    return found


def update_vectors(corpus: Corpus, model: str | None = None) -> int:
    """Embed new and changed records, drop deleted ones, and return how many were embedded."""
    records = {r.doc_id: record_text(r) for r in [*corpus.provisions, *corpus.precedents]}
    vectors = load_vectors(corpus, model)
    todo = [i for i in records if i not in vectors]
    if todo:
        vectors |= dict(zip(todo, embed_patiently([records[i] for i in todo], model)))
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        index_file(model),
        ids=np.array(list(records)),
        prints=np.array([fingerprint(t) for t in records.values()]),
        vectors=np.stack([vectors[i] for i in records]),
    )
    return len(todo)


if __name__ == "__main__":
    try:
        print(f"Embedded {update_vectors(load_corpus())} records into {index_file().name}")
    except EmbeddingError as e:
        sys.exit(f"Could not create vectors: {e}")
