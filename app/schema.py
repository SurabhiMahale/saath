"""Data models: the legal corpus going in, and the structured answer coming out."""

from datetime import date
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

OFFICIAL_HOSTS = ("indiacode.gov.in", "indiacode.nic.in", "indiankanoon.org")


class Domain(str, Enum):
    MOTOR_VEHICLE = "motor_vehicle_accident"
    PROPERTY = "property_conflict"
    CONSUMER = "consumer_rights"
    GENERAL = "general_dispute"  # also used for criminal law, which applies in every domain


class Category(str, Enum):
    CRIMINAL = "criminal"
    CIVIL = "civil"
    CONSUMER = "consumer"
    TRAFFIC = "traffic"


class TextKind(str, Enum):
    """How far the wording of a record can be trusted. Only OFFICIAL text may be quoted as the law."""

    OFFICIAL = "official"      # matches the official text (cuts are marked "...")
    UNCHECKED = "unchecked"    # reads like official text, but not compared with a current copy
    PARAPHRASE = "paraphrase"  # someone's rewording of the section
    SUMMARY = "summary"        # summary of a judgment


class Phase(str, Enum):
    """The six stages of an action plan, in order."""

    IMMEDIATE_ACTION = "immediate_action"
    POLICE = "police_administrative"
    EVIDENCE = "evidentiary_documentation"
    LEGAL_NOTICE = "legal_notice"
    FILING = "forum_filing"
    LIMITATION_APPEAL = "limitation_appeal"


class StrictModel(BaseModel):
    # extra="forbid": a misspelt field in the JSON is an error, not silently ignored.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# --- Corpus ---------------------------------------------------------------


class SourceRecord(StrictModel):
    """Fields shared by statutes and judgments."""

    doc_id: str = Field(pattern=r"^[A-Za-z0-9_]+$")
    title: str = Field(min_length=3)
    text: str = Field(min_length=40)
    text_kind: TextKind
    source_url: HttpUrl
    domain: Domain
    note: str | None = None  # our own comment; never mixed into `text`

    @field_validator("source_url")
    @classmethod
    def official_source_only(cls, url: HttpUrl) -> HttpUrl:
        host = (url.host or "").removeprefix("www.")
        if url.scheme != "https" or host not in OFFICIAL_HOSTS:
            raise ValueError(f"source must be an https link to one of {OFFICIAL_HOSTS}")
        return url


class LegalProvision(SourceRecord):
    """One section of an Act."""

    act_name: str = Field(min_length=3)
    section_number: str = Field(pattern=r"^\d+[A-Z]*(\(\w+\))*$")  # 166, 53A, 2(11)
    year: int = Field(ge=1800, le=2100)
    category: Category
    effective_from: date | None = None  # when this version began to apply; None = not confirmed
    repealed_on: date | None = None     # first day it no longer applies to new events
    replaced_by: str | None = None      # doc_id of the section that replaced it

    @model_validator(mode="after")
    def dates_in_order(self) -> "LegalProvision":
        if self.effective_from and self.repealed_on and self.repealed_on <= self.effective_from:
            raise ValueError("repealed_on must be after effective_from")
        if self.replaced_by and not self.repealed_on:
            raise ValueError("replaced_by needs repealed_on")
        return self

    def applies_on(self, day: date) -> bool:
        """Did this section apply to something that happened on `day`? An unknown start date counts as yes."""
        started = self.effective_from is None or self.effective_from <= day
        ended = self.repealed_on is not None and day >= self.repealed_on
        return started and not ended


class LegalPrecedent(SourceRecord):
    """One judgment."""

    court: str
    citation: str
    year: int = Field(ge=1800, le=2100)
    disposition: str | None = None


# --- Search results and answer --------------------------------------------


class RetrievedContext(StrictModel):
    """One search hit."""

    source: LegalProvision | LegalPrecedent
    score: float = 0.0


class ActionStep(StrictModel):
    step_number: int = Field(ge=1)
    phase: Phase
    title: str
    description: str
    authority: str  # where to go: police station, tribunal, consumer commission
    deadline: str | None = None
    source_ids: list[str] = Field(default_factory=list)


class Citation(StrictModel):
    """Points to a corpus record by ID. Name, section and link are looked up, so the LLM can't invent them."""

    source_id: str
    why_it_applies: str


class FinalAnswer(StrictModel):
    summary: str
    domain: Domain
    action_plan: list[ActionStep]
    citations: list[Citation]
    coverage_note: str | None = None  # set when no law in the corpus applies
