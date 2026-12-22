"""Time limits, worked out by code from the checked table. The model never writes one."""

import calendar
from datetime import date, timedelta

from app.schema import Deadline

FROM_INCIDENT = {"the last incident", "the offence"}


def last_day(d: Deadline, start: date) -> date:
    if d.unit == "days":
        return start + timedelta(days=d.amount)
    months = start.month - 1 + d.amount * (12 if d.unit == "years" else 1)
    year, month = start.year + months // 12, months % 12 + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def describe(d: Deadline, incident: date | None = None) -> str:
    text = f"{d.amount} {d.unit} from {d.counted_from}"
    if incident and d.counted_from in FROM_INCIDENT:
        text += f" (about {last_day(d, incident):%d %B %Y})"
    return text + "." + (f" {d.note}" if d.note else "")


def for_sources(source_ids: list[str], deadlines: dict[str, Deadline], incident: date | None) -> str | None:
    found = [describe(d, incident) for d in deadlines.values() if set(d.applies_to) & set(source_ids)]
    return " ".join(found) or None
