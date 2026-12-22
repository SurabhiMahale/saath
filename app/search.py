"""Search the laws in force on a given date, by meaning and by exact words.

By default ("auto") we search by meaning, and add exact words when the question names a section or when
meaning search is unavailable. On our test questions, always mixing in word search gave worse results:
everyday words such as "house" or "money" match the wrong laws. See eval/compare_search.py.
"""

import logging
import math
import re
from collections import Counter
from collections.abc import Callable
from datetime import date
from typing import Literal

import numpy as np
from qdrant_client import QdrantClient, models

from app.embeddings import EmbeddingError, embed, load_vectors, record_text
from app.ingest import Corpus
from app.schema import Domain, LegalProvision, RetrievedContext

log = logging.getLogger(__name__)
Mode = Literal["auto", "hybrid", "meaning", "words"]

NAME = "laws"
RRF_K = 60
MEANING_WEIGHT = 1.0  # compared with 1.0 for word search, when both are used
CANDIDATES = 20  # taken from each list before they are combined
OPEN_START, OPEN_END = 0, 99_999_999

_ACTS = r"(?:ipc|bnss?|cr\.?pc|pocso|posh)"
# "section 85", "BNS 78", "354D", "498-A", "POSH Act section 9". Not "12 year old" or "in 2023".
NAMES_A_SECTION = re.compile(
    rf"\b(?:sections?|sec\.?|s\.|{_ACTS})\s*(?:act\s*)?\d+|\b\d+[a-z]?\s+{_ACTS}\b|\b\d{{2,3}}-?[a-d]\b", re.I
)

STOPWORDS = frozenset(
    "a an and any are as at be been by can do does for from has have he her him his how i if in into is it its me my "
    "no not of on or our she should so such that the their them there they this to was we were what when where which "
    "who whom will with would you your".split()
)


def tokenize(text: str) -> list[str]:
    """Lower-case words. Section numbers such as 498A stay whole; '498-A' becomes '498a'."""
    text = re.sub(r"(\d+)-([a-z])\b", r"\1\2", text.lower())
    words = [w for w in re.findall(r"[a-z0-9]+", text) if w not in STOPWORDS]
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words]


def as_number(day: date) -> int:
    return day.year * 10_000 + day.month * 100 + day.day


class LawSearch:
    def __init__(
        self,
        corpus: Corpus,
        vectors: dict[str, np.ndarray] | None = None,
        embed_query: Callable[[list[str]], np.ndarray] = embed,
    ):
        self.records = [*corpus.provisions, *corpus.precedents]
        vectors = load_vectors(corpus) if vectors is None else vectors
        self.has_vectors = all(r.doc_id in vectors for r in self.records)
        if not self.has_vectors:
            log.warning("Vectors are missing or out of date: searching by words only. Run python -m app.embeddings")
        self._embed = embed_query
        self._client = QdrantClient(":memory:")
        self._build(vectors)

    def _build(self, vectors: dict[str, np.ndarray]) -> None:
        size = len(next(iter(vectors.values()))) if self.has_vectors else 1
        self._client.create_collection(
            NAME,
            vectors_config={"meaning": models.VectorParams(size=size, distance=models.Distance.COSINE)},
            sparse_vectors_config={"words": models.SparseVectorParams()},
        )
        # "ipc", "bns" and "posh" are not in the law text, but people type them. They are in the doc_id.
        docs = [tokenize(record_text(r)) + r.doc_id.lower().split("_")[:1] for r in self.records]
        self._vocabulary = {w: i for i, w in enumerate(sorted({w for d in docs for w in d}))}
        in_docs = Counter(w for d in docs for w in set(d))
        average = sum(map(len, docs)) / len(docs)
        points = []
        for i, (r, words) in enumerate(zip(self.records, docs)):
            vector: dict = {"words": self._bm25(words, in_docs, len(docs), average)}
            if self.has_vectors:
                vector["meaning"] = vectors[r.doc_id].tolist()
            start = end = None
            if isinstance(r, LegalProvision):
                start, end = r.effective_from, r.repealed_on
            payload = {
                "domain": r.domain.value,
                "start": as_number(start) if start else OPEN_START,
                "end": as_number(end) if end else OPEN_END,
            }
            points.append(models.PointStruct(id=i, vector=vector, payload=payload))
        self._client.upsert(NAME, points)

    def _bm25(self, words: list[str], in_docs: Counter, total: int, average: float) -> models.SparseVector:
        """BM25 weight of each word. A query then scores by adding the weights of the words it contains."""
        k1, b = 1.5, 0.75
        counts = Counter(words)
        length = k1 * (1 - b + b * len(words) / average)
        return models.SparseVector(
            indices=[self._vocabulary[w] for w in counts],
            values=[
                math.log(1 + (total - in_docs[w] + 0.5) / (in_docs[w] + 0.5)) * n * (k1 + 1) / (n + length)
                for w, n in counts.items()
            ],
        )

    def search(
        self,
        query: str,
        on: date | None = None,
        limit: int = 5,
        domains: list[Domain] | None = None,
        mode: Mode = "auto",
        meaning_weight: float = MEANING_WEIGHT,
    ) -> list[RetrievedContext]:
        """Best matches among laws in force on `on` (today if not given)."""
        if mode == "auto":
            mode = "hybrid" if NAMES_A_SECTION.search(query) else "meaning"
        day = as_number(on or date.today())
        rules = [
            models.FieldCondition(key="start", range=models.Range(lte=day)),
            models.FieldCondition(key="end", range=models.Range(gt=day)),
        ]
        if domains:
            rules.append(models.FieldCondition(key="domain", match=models.MatchAny(any=[d.value for d in domains])))
        allowed = models.Filter(must=rules)

        lists, weights = [], []
        if mode != "words" and self.has_vectors:
            try:
                vector = self._embed([query])[0].tolist()
                lists.append(models.QueryRequest(query=vector, using="meaning", filter=allowed, limit=CANDIDATES))
                weights.append(meaning_weight)
            except EmbeddingError as e:
                log.warning("Search by meaning failed (%s): using words only", e)
        known = sorted({self._vocabulary[w] for w in tokenize(query) if w in self._vocabulary})
        if known and (mode != "meaning" or not lists):
            sparse = models.SparseVector(indices=known, values=[1.0] * len(known))
            lists.append(models.QueryRequest(query=sparse, using="words", filter=allowed, limit=CANDIDATES))
            weights.append(1.0)
        if not lists:
            return []
        # Weighted rank fusion. We do it here because Qdrant's weights divide the rank instead of
        # multiplying the score; with k=60, a higher weight made the favoured list matter less.
        scores: Counter[int] = Counter()
        for weight, found in zip(weights, self._client.query_batch_points(NAME, lists)):
            for rank, point in enumerate(found.points, 1):
                scores[point.id] += weight / (RRF_K + rank)
        return [RetrievedContext(source=self.records[i], score=s) for i, s in scores.most_common(limit)]
