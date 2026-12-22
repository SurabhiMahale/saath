"""Load the legal corpus from JSON, check every record, and report the bad ones.

Run: python -m app.ingest
"""

import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from app.schema import LegalPrecedent, LegalProvision, SourceRecord

CORPUS_DIR = Path(__file__).resolve().parent.parent / "data" / "corpus"


class CorpusError(Exception):
    """The corpus has bad records."""


@dataclass
class Corpus:
    provisions: list[LegalProvision] = field(default_factory=list)
    precedents: list[LegalPrecedent] = field(default_factory=list)


def _load_file(path: Path, model: type[SourceRecord], errors: list[str]) -> list:
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        errors.append(f"{path.name}: {e}")
        return []
    if not isinstance(rows, list):
        errors.append(f"{path.name}: expected a list of records")
        return []
    good = []
    for i, row in enumerate(rows):
        try:
            good.append(model.model_validate(row))
        except ValidationError as e:
            name = row.get("doc_id", "no doc_id") if isinstance(row, dict) else "not an object"
            for err in e.errors():
                where = ".".join(map(str, err["loc"])) or "record"
                errors.append(f"{path.name}[{i}] {name}: {where}: {err['msg']}")
    return good


def load_corpus(folder: Path = CORPUS_DIR) -> Corpus:
    """Return the corpus, or raise CorpusError listing every problem at once."""
    errors: list[str] = []
    corpus = Corpus(
        provisions=_load_file(folder / "statutes.json", LegalProvision, errors),
        precedents=_load_file(folder / "judgments.json", LegalPrecedent, errors),
    )
    ids = Counter(r.doc_id for r in [*corpus.provisions, *corpus.precedents])
    errors += [f"duplicate doc_id: {i}" for i, n in ids.items() if n > 1]
    if not errors:  # with bad records left out, a missing link would be a false alarm
        errors += [
            f"{p.doc_id}: replaced_by points to unknown {p.replaced_by}"
            for p in corpus.provisions
            if p.replaced_by and p.replaced_by not in ids
        ]
    if errors:
        raise CorpusError("\n".join(errors))
    return corpus


def main() -> int:
    try:
        corpus = load_corpus()
    except CorpusError as e:
        print(f"Corpus is broken:\n{e}")
        return 1
    records = [*corpus.provisions, *corpus.precedents]
    print(f"Loaded {len(corpus.provisions)} provisions and {len(corpus.precedents)} judgments")
    for label, attr in (("domain", "domain"), ("text kind", "text_kind")):
        print(f"\nBy {label}:")
        for value, n in Counter(getattr(r, attr).value for r in records).most_common():
            print(f"  {value:<24}{n}")
    undated = [p.doc_id for p in corpus.provisions if p.effective_from is None]
    print(f"\nStart date not confirmed: {', '.join(undated) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
