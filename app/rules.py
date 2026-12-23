"""Helplines, deadlines and authorities. Code uses these directly, so the model can't change them."""

import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import TypeAdapter

from app.guardrails.limits import lengths
from app.ingest import Corpus, CorpusError
from app.schema import Authority, Companion, Deadline, Helpline

RULES_DIR = Path(__file__).resolve().parent.parent / "data" / "rules"


@dataclass(frozen=True)
class Rules:
    helplines: dict[str, Helpline]
    deadlines: dict[str, Deadline]
    authorities: dict[str, Authority]
    companions: dict[str, Companion]


def _load(path: Path, model: type) -> dict:
    rows = TypeAdapter(list[model]).validate_json(path.read_bytes())
    if len({r.id for r in rows}) != len(rows):
        raise CorpusError(f"{path.name}: duplicate id")
    return {r.id: r for r in rows}


def load_rules(corpus: Corpus, folder: Path = RULES_DIR) -> Rules:
    """Load the rules, checking that each quote really is in the law it cites."""
    rules = Rules(
        helplines=_load(folder / "helplines.json", Helpline),
        deadlines=_load(folder / "deadlines.json", Deadline),
        authorities=_load(folder / "authorities.json", Authority),
        companions=_load(folder / "companions.json", Companion),
    )
    laws = {p.doc_id: p for p in corpus.provisions}
    errors = []
    for rule in [*rules.deadlines.values(), *rules.authorities.values(), *rules.companions.values()]:
        if rule.source_id not in laws:
            errors.append(f"{rule.id}: unknown source {rule.source_id}")
        elif rule.quote not in laws[rule.source_id].text:
            errors.append(f"{rule.id}: quote not found in {rule.source_id}")
    for d in rules.deadlines.values():
        if not lengths(f"{d.amount} {d.unit}") <= lengths(d.quote):
            errors.append(f"{d.id}: {d.amount} {d.unit} is not what its quote says")
        errors += [f"{d.id}: applies to unknown {i}" for i in d.applies_to if i not in laws]
    for c in rules.companions.values():
        errors += [f"{c.id}: goes with unknown {i}" for i in c.when if i not in laws]
    if errors:
        raise CorpusError("\n".join(errors))
    return rules
