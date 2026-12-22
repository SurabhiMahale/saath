"""Search tests. They use made-up vectors, so they need no API key."""

from datetime import date

import numpy as np
import pytest

from app.embeddings import EmbeddingError, load_vectors
from app.ingest import load_corpus
from app.schema import Domain
from app.search import NAMES_A_SECTION, LawSearch, tokenize

NOW, BEFORE = date(2026, 12, 1), date(2023, 5, 10)


@pytest.fixture(scope="module")
def corpus():
    return load_corpus()


def make(corpus, embed_query):
    """Each record points in its own direction, so a query vector can pick one exactly."""
    records = [*corpus.provisions, *corpus.precedents]
    eye = np.eye(len(records), dtype=np.float32)
    return LawSearch(corpus, {r.doc_id: eye[i] for i, r in enumerate(records)}, embed_query)


def pointing_at(corpus, doc_id):
    ids = [r.doc_id for r in [*corpus.provisions, *corpus.precedents]]
    return lambda texts: np.eye(len(ids), dtype=np.float32)[[ids.index(doc_id)]]


@pytest.fixture(scope="module")
def offline(corpus):
    def fail(texts):
        raise EmbeddingError("offline")

    return make(corpus, fail)


def ids(found):
    return [f.source.doc_id for f in found]


def test_saved_vectors_match_the_corpus(corpus):
    """If this fails, the laws changed: run python -m app.embeddings"""
    assert len(load_vectors(corpus)) == len(corpus.provisions) + len(corpus.precedents)


def test_meaning_search_finds_the_closest_vector(corpus):
    engine = make(corpus, pointing_at(corpus, "bns_2023_s78"))
    assert ids(engine.search("he follows me", NOW))[0] == "bns_2023_s78"


@pytest.mark.parametrize("query, day, expected", [("498A", BEFORE, "ipc_1860_s498A"), ("BNS 78", NOW, "bns_2023_s78")])
def test_section_number_works_without_gemini(offline, query, day, expected):
    assert expected in ids(offline.search(query, day, limit=3))  # a judgment about it may come first


def test_only_laws_in_force_on_the_date_are_returned(corpus, offline):
    laws = {p.doc_id: p for p in corpus.provisions}
    for day in (BEFORE, date(2024, 6, 30), date(2024, 7, 1), NOW):
        found = ids(offline.search("cruelty stalking dowry assault woman police", day, limit=50))
        assert found and all(laws[i].applies_on(day) for i in found if i in laws)


def test_even_a_perfect_match_is_hidden_if_repealed(corpus):
    engine = make(corpus, pointing_at(corpus, "ipc_1860_s498A"))
    assert "ipc_1860_s498A" in ids(engine.search("cruelty", BEFORE, limit=50))
    assert "ipc_1860_s498A" not in ids(engine.search("cruelty", NOW, limit=50))


def test_topic_filter(offline):
    found = offline.search("complaint woman", NOW, limit=50, domains=[Domain.WORKPLACE_HARASSMENT])
    assert found and {f.source.domain for f in found} == {Domain.WORKPLACE_HARASSMENT}


def test_nonsense_returns_nothing_offline(offline):
    assert offline.search("zzzz qqqq", NOW) == []


def test_section_numbers_stay_whole():
    assert tokenize("Section 498-A and 354D") == ["section", "498a", "354d"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("section 85", True), ("IPC 498A", True), ("498-a case", True), ("354 IPC", True), ("POSH Act 9", True),
        ("a 12 year old girl", False), ("in 2023 he followed me", False), ("I have 2 children", False),
    ],
)
def test_spotting_a_section_name(text, expected):
    assert bool(NAMES_A_SECTION.search(text)) is expected
