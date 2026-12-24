"""Tools for follow-up questions. Each is plain code over checked data: none can send, file or delete anything."""

import json
from collections.abc import Iterable
from datetime import date
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from app.deadlines import FROM_INCIDENT, describe, last_day
from app.rag_baseline import format_source
from app.rules import RULES_DIR, Rules
from app.schema import RetrievedContext
from app.search import LawSearch


class Topic(str, Enum):
    DOMESTIC_VIOLENCE = "domestic_violence"
    DOWRY = "dowry"
    SEXUAL_OFFENCES = "sexual_offences"
    WORKPLACE_HARASSMENT = "workplace_harassment"


class DraftKind(str, Enum):
    POLICE = "police_complaint"
    WORKPLACE = "workplace_complaint"
    PROTECTION_OFFICER = "protection_officer_letter"
    LEGAL_AID = "legal_aid_request"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SearchLaw(Input):
    """Search the checked laws. Use before answering any question about what the law says."""

    query: str = Field(min_length=3, max_length=300)


class CalculateDeadline(Input):
    """Work out the last day for a time limit. Without a start date, describes the limit."""

    deadline_id: str = Field(description="One of: DEADLINES")
    start_date: date | None = None


class FindAuthority(Input):
    """Find where she can go: police, Protection Officer, workplace committee, court or legal aid."""

    topic: Topic


class EvidenceChecklist(Input):
    """List what to save as evidence, and how."""

    topic: Topic


class DraftDocument(Input):
    """Prepare a letter from facts she gave. She must review and approve it. Leave unknown facts empty."""

    kind: DraftKind
    what_happened: str = Field(max_length=3000, description="First person, past tense, only facts she stated")
    when: str = Field(default="", max_length=200)
    where: str = Field(default="", max_length=200)
    other_person: str = Field(default="", max_length=200, description="Relation only, such as 'my husband'. No names")
    witnesses_or_proof: str = Field(default="", max_length=500)


class DraftFields(DraftDocument):
    """What the website sends back after she has edited the draft."""

    my_name: str = Field(default="", max_length=100)
    my_contact: str = Field(default="", max_length=200)
    office: str = Field(default="", max_length=200)


DRAFTS = {
    DraftKind.POLICE: ("The Officer in Charge", "Police station", "Complaint for registration of an FIR",
        "I request you to record this information, register an FIR if an offence is made out, and give me a free copy."),
    DraftKind.WORKPLACE: ("The Internal Committee / Local Committee", "Workplace or district", "Complaint of sexual harassment at the workplace",
        "I request the Committee to look into this complaint under the Sexual Harassment of Women at Workplace "
        "(Prevention, Prohibition and Redressal) Act, 2013."),
    DraftKind.PROTECTION_OFFICER: ("The Protection Officer", "District", "Information about domestic violence",
        "I request your help under the Protection of Women from Domestic Violence Act, 2005, including help with an "
        "application to the Magistrate if I choose to make one."),
    DraftKind.LEGAL_AID: ("The Secretary, Legal Services Authority", "District", "Request for free legal aid",
        "I request free legal services. I understand that a woman is entitled to apply under section 12 of the Legal "
        "Services Authorities Act, 1987."),
}  # fmt: skip


def write_draft(d: DraftFields) -> str:
    """Fill the fixed letter with her facts. The model never writes this wording."""
    to, place, subject, request = DRAFTS[d.kind]
    lines = [
        "To,", to, d.office.strip() or f"[{place}]", "", f"Subject: {subject}", "", "Respected Sir/Madam,", "",
        f"My name is {d.my_name.strip() or '[your name]'}. I want to report the following.", "",
        f"What happened: {d.what_happened.strip() or '[describe what happened]'}",
        f"When: {d.when.strip() or '[date and time]'}",
        f"Where: {d.where.strip() or '[place]'}",
        f"Person involved: {d.other_person.strip() or '[name, or how you know them]'}",
        f"Witnesses or proof: {d.witnesses_or_proof.strip() or '[if any]'}", "", request, "",
        "The facts above are true to the best of my knowledge.", "",
        f"Name: {d.my_name.strip() or '[your name]'}", f"Contact: {d.my_contact.strip() or '[a safe phone number or address]'}",
        "Date: [date]", "Signature:",
    ]  # fmt: skip
    return "\n".join(lines)


class Toolbox:
    """Runs tools for one follow-up, and remembers which laws were found and any draft."""

    SHAPES = {
        "search_law": SearchLaw,
        "calculate_deadline": CalculateDeadline,
        "find_authority": FindAuthority,
        "evidence_checklist": EvidenceChecklist,
        "draft_document": DraftDocument,
    }

    def __init__(self, engine: LawSearch, rules: Rules, on: date | None = None, folder: Path = RULES_DIR, given: Iterable[date] = ()):
        self.engine, self.rules, self.on = engine, rules, on
        self.given = sorted(given)  # dates she wrote herself
        self.evidence = {e["id"]: e for e in json.loads((folder / "evidence.json").read_text(encoding="utf-8"))}
        self.found: dict[str, RetrievedContext] = {}
        self.draft: DraftDocument | None = None
        self.last_days: dict[date, date] = {}  # each last day that was worked out, and the date it is counted from

    def specs(self) -> list[dict]:
        ids = "; ".join(f"{d.id} ({d.title})" for d in self.rules.deadlines.values())
        specs = []
        for name, shape in self.SHAPES.items():
            schema = json.loads(json.dumps(shape.model_json_schema()).replace("DEADLINES", ids))
            specs.append({"type": "function", "function": {"name": name, "description": shape.__doc__, "parameters": schema}})
        return specs

    def run(self, name: str, arguments: str) -> str:
        """The tool's answer as text. A wrong name or input gives an error the model can read, never a crash."""
        if name not in self.SHAPES:
            return "Error: there is no such tool."
        try:
            return getattr(self, name)(self.SHAPES[name].model_validate_json(arguments or "{}"))
        except ValueError as e:  # pydantic's errors are ValueErrors
            return f"Error: wrong input. {str(e)[:300]}"

    def search_law(self, a: SearchLaw) -> str:
        hits = self.engine.search(a.query, self.on, 4)
        self.found.update({c.source.doc_id: c for c in hits})
        return "\n\n".join(format_source(c)[:2500] for c in hits) or "Nothing found."

    def calculate_deadline(self, a: CalculateDeadline) -> str:
        d = self.rules.deadlines.get(a.deadline_id)
        if d is None:
            return "Error: unknown deadline_id. Use one of: " + ", ".join(self.rules.deadlines)
        # The date she picked in the calendar never reaches the AI, so it is used here.
        start = a.start_date or (self.on if d.counted_from in FROM_INCIDENT else None)
        text = f"{d.title}: {describe(d)} Source: {d.source_id}."
        if start is None:
            # Worked out for each date she wrote, because the AI once asked her for a date she had already given.
            for x in self.given[:2]:
                text += f" If that was on {x:%d %B %Y}, the last day is about {last_day(d, x):%d %B %Y}: tell her."
            return text
        self.last_days[last_day(d, start)] = start
        return text + f" Counted from {start}, the last day is about {last_day(d, start):%d %B %Y}. Tell her this date."

    def find_authority(self, a: FindAuthority) -> str:
        rows = [x for x in self.rules.authorities.values() if a.topic.value in {d.value for d in x.domains}]
        return "\n".join(f"- {x.title}: {x.when} (source: {x.source_id})" for x in rows)

    def evidence_checklist(self, a: EvidenceChecklist) -> str:
        return "\n".join(f"- {i}" for i in self.evidence[a.topic.value]["items"] + self.evidence["any"]["items"])

    def draft_document(self, a: DraftDocument) -> str:
        self.draft = a
        return "The draft is ready for her to review on screen. It has not been sent. Tell her to check every fact, fill in the blanks and approve it."
