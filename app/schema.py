"""Data models: the legal corpus going in, and the structured answer coming out."""

from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

OFFICIAL_HOSTS = ("indiacode.gov.in", "indiacode.nic.in", "registry.opendata.aws")


class Domain(str, Enum):
    DOMESTIC_VIOLENCE = "domestic_violence"
    DOWRY = "dowry"
    SEXUAL_OFFENCES = "sexual_offences"
    WORKPLACE_HARASSMENT = "workplace_harassment"
    PROCEDURE = "procedure"  # police, courts, medical help and legal aid; useful for every topic
    GENERAL = "general"  # other laws that can apply to any topic, such as threats


class Category(str, Enum):
    CRIMINAL = "criminal"
    CIVIL = "civil"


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
    last_checked: date | None = None  # when the text was last compared with its source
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
    """One extract from a judgment, in the court's own words (never the editor's summary)."""

    topic: str  # what the extract decides, in plain words
    court: str
    pages: str = Field(pattern=r"^\d+(-\d+)?$")  # page numbers in the S.C.R. report
    citation: str
    year: int = Field(ge=1800, le=2100)


# --- Fixed rules (used by code, never written by the model) ----------------


class Helpline(StrictModel):
    id: str
    number: str = Field(pattern=r"^\d{3,5}$")
    name: str
    use_for: str
    source_url: HttpUrl
    last_checked: date


class LawRule(StrictModel):
    """A rule taken from a corpus section. `quote` must appear word for word in that section."""

    id: str
    title: str
    source_id: str
    quote: str = Field(min_length=10)


class DeadlineWords(StrictModel):
    title: str
    counted_from: str
    note: str | None = None


class Deadline(LawRule):
    amount: int = Field(ge=1)
    unit: Literal["days", "months", "years"]
    counted_from: str
    applies_to: list[str]  # doc_ids of the sections it covers
    note: str | None = None
    words: dict[Literal["hinglish", "hindi"], DeadlineWords] = Field(min_length=2)  # the same in her language


class Authority(LawRule):
    domains: list[Domain]
    when: str


class Companion(LawRule):
    """A law that belongs with others: if one of `when` fits her story, this one is always shown too."""

    when: list[str] = Field(min_length=1)  # doc_ids
    reason: dict[Literal["english", "hinglish", "hindi"], str] = Field(min_length=3)  # fixed words, in every language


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
    missing_fact: str | None = None  # set when the law only may apply


class ReplyLanguage(str, Enum):
    ENGLISH = "english"
    HINGLISH = "hinglish"  # Hindi in English letters
    HINDI = "hindi"
    OTHER = "other"


class FinalAnswer(StrictModel):
    reply_language: ReplyLanguage  # first, so the model settles the language before writing
    summary: str
    domain: Domain
    action_plan: list[ActionStep]
    citations: list[Citation]
    coverage_note: str | None = None  # set when no law in the corpus applies
