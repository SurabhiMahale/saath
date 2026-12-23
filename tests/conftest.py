import os

os.environ["TRACE_FILE"] = "off"  # tests must not add to the real traces

import pytest

from app.assistant import Assistant, Steps
from app.budget import Budget, budget
from app.ingest import load_corpus
from app.rules import load_rules
from app.schema import RetrievedContext
from tests.helpers import FakeEngine, plan, step, verdict


@pytest.fixture(autouse=True)
def fresh_budget():
    budget.__dict__.update(Budget().__dict__)


@pytest.fixture(scope="module")
def corpus():
    return load_corpus()


@pytest.fixture
def build(corpus):
    """An assistant with fake model steps. `plans` are returned in turn; `support` is a result or an error."""
    laws = {r.doc_id: r for r in [*corpus.provisions, *corpus.precedents]}

    def make(read, fits=(verdict(),), plans=None, support=None, engine=None):
        sent, plans = [], list(plans or [plan(step())])

        def reader(text, today):
            sent.append(text)
            if isinstance(read, Exception):
                raise read
            return read, "m"

        def fit(text, on, sources, language):
            return [(RetrievedContext(source=laws[v.source_id]), v) for v in fits]

        def write(text, on, kept, language, problems):
            sent.append(text)
            sent.extend(problems)
            return (plans.pop(0) if len(plans) > 1 else plans[0]), "m"

        def check(p, text, kept):
            if isinstance(support, Exception):
                raise support
            return dict(support or {})

        engine = engine or FakeEngine()
        return Assistant(engine, corpus, load_rules(corpus), Steps(reader, fit, write, check)), sent

    return make
