import json
import shutil
from datetime import date

import pytest

from app.ingest import CORPUS_DIR, CorpusError, load_corpus
from app.rules import RULES_DIR, load_rules
from app.schema import Domain, TextKind


@pytest.fixture
def broken(tmp_path):
    """Copy the corpus, change its first statute, and return the load error."""

    def run(change):
        for f in CORPUS_DIR.glob("*.json"):
            shutil.copy(f, tmp_path)
        path = tmp_path / "statutes.json"
        rows = json.loads(path.read_text(encoding="utf-8"))
        change(rows)
        path.write_text(json.dumps(rows), encoding="utf-8")
        with pytest.raises(CorpusError) as e:
            load_corpus(tmp_path)
        return str(e.value)

    return run


@pytest.fixture(scope="module")
def by_id():
    return {p.doc_id: p for p in load_corpus().provisions}


def test_full_corpus_loads():
    corpus = load_corpus()
    provisions = corpus.provisions
    assert (len(provisions), len(corpus.precedents)) == (85, 6)
    assert {p.domain for p in provisions} == set(Domain)


@pytest.mark.parametrize(
    "field, value",
    [
        ("text", ""),
        ("source_url", "https://example.com/law"),
        ("domain", "tax"),
        ("section_number", "Section 316"),
        ("sectoin", "316"),
        ("repealed_on", "1900-01-01"),
    ],
)
def test_bad_field_is_rejected_by_name(broken, field, value):
    message = broken(lambda rows: rows[0].update({field: value}))
    assert "dv_2005_s2" in message and field in message


def test_every_bad_record_is_reported(broken):
    def change(rows):
        del rows[0]["text"]
        del rows[1]["text"]

    message = broken(change)
    assert "statutes.json[0]" in message and "statutes.json[1]" in message


def test_duplicate_id_is_rejected(broken):
    assert "duplicate doc_id" in broken(lambda rows: rows.append(rows[0]))


def test_unknown_replacement_is_rejected(broken):
    def change(rows):
        next(r for r in rows if r.get("replaced_by"))["replaced_by"] = "nope"

    assert "unknown nope" in broken(change)


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(CorpusError, match="statutes.json"):
        load_corpus(tmp_path)


@pytest.mark.parametrize("day, old, new", [(date(2024, 6, 30), True, False), (date(2024, 7, 1), False, True)])
def test_criminal_law_switches_on_1_july_2024(by_id, day, old, new):
    ipc = by_id["ipc_1860_s498A"]
    assert ipc.applies_on(day) is old
    assert by_id[ipc.replaced_by].applies_on(day) is new


def test_text_is_clean(by_id):
    for p in by_id.values():
        for junk in ("<", "&nbsp;", "\ufffd", "w.e.f", "Subs. by", "STATE AMENDMENT", "[Repealed"):
            assert junk not in p.text, (p.doc_id, junk)
        assert not p.text.lstrip("[").startswith(f"{p.section_number}."), p.doc_id


def test_current_law_is_official_and_checked(by_id):
    for p in by_id.values():
        if p.repealed_on is None:
            assert p.text_kind is TextKind.OFFICIAL and p.last_checked, p.doc_id


def test_key_wording_is_present(by_id):
    assert "property or valuable security" in by_id["dowry_1961_s2"].text
    assert '"aggrieved person" means any woman' in by_id["dv_2005_s2"].text
    assert "commits the offence of stalking" in by_id["bns_2023_s78"].text


def test_rules_match_the_law():
    rules = load_rules(load_corpus())
    assert rules.helplines["emergency"].number == "112"
    assert rules.deadlines["posh_complaint"].amount == 3


def test_rule_with_invented_quote_is_rejected(tmp_path):
    for f in RULES_DIR.glob("*.json"):
        shutil.copy(f, tmp_path)
    path = tmp_path / "deadlines.json"
    path.write_text(path.read_text(encoding="utf-8").replace("ninety days", "ninety weeks"), encoding="utf-8")
    with pytest.raises(CorpusError, match="posh_appeal: quote not found"):
        load_rules(load_corpus(), tmp_path)
