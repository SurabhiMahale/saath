"""Time limits, worked out by code from the checked table. The model never writes one."""

import calendar
from datetime import date, timedelta

from app.schema import Deadline, ReplyLanguage

FROM_INCIDENT = {"the last incident", "the offence"}
UNITS = {"hinglish": {"days": "din", "months": "mahine", "years": "saal"}, "hindi": {"days": "दिन", "months": "महीने", "years": "साल"}}
ABOUT = {"english": "about", "hinglish": "lagbhag", "hindi": "लगभग"}
MONTHS = "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()


def last_day(d: Deadline, start: date) -> date:
    if d.unit == "days":
        return start + timedelta(days=d.amount)
    months = start.month - 1 + d.amount * (12 if d.unit == "years" else 1)
    year, month = start.year + months // 12, months % 12 + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def describe(d: Deadline, incident: date | None = None, language: ReplyLanguage = ReplyLanguage.ENGLISH) -> str:
    own, lang = d.words.get(language.value), language.value if language.value in d.words else "english"
    text = f"{d.amount} {d.unit} from {d.counted_from}"
    if own:
        text = f"{own.counted_from} {'से' if lang == 'hindi' else 'se'} {d.amount} {UNITS[lang][d.unit]}"
    if incident and d.counted_from in FROM_INCIDENT:
        last = last_day(d, incident)
        text += f" ({ABOUT[lang]} {f'{last.day} {MONTHS[last.month - 1]} {last.year}' if lang == 'hindi' else f'{last:%d %B %Y}'})"
    note = own.note if own else d.note
    return text + ("।" if lang == "hindi" else ".") + (f" {note}" if note else "")


def title(d: Deadline, language: ReplyLanguage) -> str:
    return d.words[language.value].title if language.value in d.words else d.title


def for_sources(source_ids: list[str], deadlines: dict[str, Deadline], incident: date | None, language: ReplyLanguage = ReplyLanguage.ENGLISH) -> str | None:
    found = [describe(d, incident, language) for d in deadlines.values() if set(d.applies_to) & set(source_ids)]
    return " ".join(found) or None
