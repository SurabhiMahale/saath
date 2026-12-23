"""Find time limits and deadline dates in a text, in English, Hinglish and Hindi, so code can remove any we can't prove.

A length of time only counts when the sentence uses it as a limit: "within 90 days" does, "he hit me for 3 years" and
"up to three years in prison" don't. Unusual wordings can still be missed.
"""

import re
from collections.abc import Iterable
from datetime import date

Length = tuple[int, str]  # (3, "months"). Years become months and weeks become days, so equal limits compare equal.

_WORDS = [
    "one an a ek एक", "two do दो", "three teen तीन", "four chaar char चार", "five paanch panch पांच पाँच", "six chhe chhah छह छः छे",
    "seven saat सात", "eight aath आठ", "nine nau नौ", "ten das दस", "eleven", "twelve barah बारह",
]  # fmt: skip
NUMBERS = {w: n for n, words in enumerate(_WORDS, 1) for w in words.split()} | {
    "fifteen": 15, "pandrah": 15, "पंद्रह": 15, "twenty": 20, "thirty": 30, "tees": 30, "तीस": 30, "forty-five": 45,
    "sixty": 60, "saath": 60, "साठ": 60, "ninety": 90, "nabbe": 90, "नब्बे": 90, "hundred and eighty": 180,
}  # fmt: skip
_UNITS = {
    ("hours", 1): "hours? hrs? ghante ghanton घंटे घंटों", ("days", 1): "days? din dino dinon दिन दिनों",
    ("days", 7): "weeks? hafte hafton haftey हफ्ते हफ़्ते हफ्तों सप्ताह",
    ("months", 1): "months? mahine mahino mahinon maheene महीने महीनों माह", ("months", 12): "years? yrs? saal saalon sal साल सालों वर्ष वर्षों",
}  # fmt: skip
_number = "|".join(sorted(map(re.escape, NUMBERS), key=len, reverse=True))
_unit = "|".join(sorted((u for units in _UNITS.values() for u in units.split()), key=len, reverse=True))
# \b doesn't work after Hindi vowel signs, so say "no letter or sign next to it" instead.
_S, _E = r"(?<![\w\u0900-\u097F])", r"(?![\w\u0900-\u097F])"
LENGTH = re.compile(rf"{_S}(?P<n>\d+|{_number})(?:\s*\(\w+\))?[\s-]*(?:more |working |calendar |full )?(?P<u>{_unit}){_E}", re.I)

BEFORE = re.compile(
    r"(?:\bwithin|\binside|\bin the next|\bin under|\bless than|\bno later than|\bnot later than|\bat (?:the )?most|\bbefore|\bonly have|\byou have"
    r"|\b(?:file|filed|complain|complaint|report|reported|appeal|apply|register|submit|lodge|approach)\b[^.;]{0,60}\b(?:in|after))"
    r"(?: (?:only|about|around|a|the|maximum|period|of|first|next|just))*\s*$", re.I)  # fmt: skip
AFTER = re.compile(
    r"^\s*(?:from (?:the|when|that)|(?:of|after) (?:the|this|that|last|getting|receiving) ?\w* ?(?:incident|order|recommendations?|offence|date|event|harassment)"
    r"|to (?:file|complain|report|appeal|apply|register|submit|lodge|make|go|approach)|limit|deadline|window"
    r"|(?:ke|k) (?:andar|andr|bhitar|bheetar|pehle)|(?:की|के) (?:भीतर|अंदर|अन्दर|पहले|समय))", re.I)  # fmt: skip
ABOUT_A_LIMIT = re.compile(
    r"\btime[- ]?(?:limits?|frame|barred)|\bdeadlines?\b|\blimitation\b|\btoo late\b|\bexpires?\b|\blast (?:day|date)\b|\bsamay ?seema|\baakhri (?:din|tareekh)"
    r"|समय[- ]?सीमा|आखिरी (?:दिन|तारीख)|आख़िरी", re.I)  # fmt: skip

_MONTHS = [
    "january jan janvari जनवरी", "february feb farvari फरवरी फ़रवरी", "march mar मार्च", "april apr अप्रैल", "may मई", "june jun जून",
    "july jul julai जुलाई", "august aug agast अगस्त", "september sept sep सितंबर सितम्बर", "october oct अक्टूबर अक्तूबर",
    "november nov नवंबर नवम्बर", "december dec दिसंबर दिसम्बर",
]  # fmt: skip
MONTHS = {w: n for n, words in enumerate(_MONTHS, 1) for w in words.split()}
_month = "|".join(sorted(MONTHS, key=len, reverse=True))
DATE = re.compile(
    rf"(?P<y1>\d{{4}})-(?P<m1>\d\d?)-(?P<d1>\d\d?)|(?P<d2>\d\d?)[/.-](?P<m2>\d\d?)[/.-](?P<y2>\d{{4}})"
    rf"|(?P<d3>\d\d?)(?:st|nd|rd|th)?\s+(?:of )?(?P<m3>{_month}){_E},?\s+(?P<y3>\d{{4}})|{_S}(?P<m4>{_month})\s+(?P<d4>\d\d?)(?:st|nd|rd|th)?,?\s+(?P<y4>\d{{4}})",
    re.I)  # fmt: skip
SENTENCE = re.compile(r"(?<=[.!?।])\s+|\n+")


def _length(m: re.Match) -> Length:
    word, unit = m["n"].lower(), m["u"].lower()
    number = int(word) if word.isdigit() else NUMBERS[word]
    for (name, times), spellings in _UNITS.items():
        if re.fullmatch(spellings.replace(" ", "|"), unit):
            return number * times, name
    raise AssertionError(unit)


def lengths(text: str) -> set[Length]:
    """Every length of time in the text, whatever it is about."""
    return {_length(m) for m in LENGTH.finditer(text)}


def dates(text: str) -> set[date]:
    found = set()
    for m in DATE.finditer(text):
        y, mo, d = next((m[f"y{i}"], m[f"m{i}"], m[f"d{i}"]) for i in "1234" if m[f"y{i}"])
        try:
            found.add(date(int(y), int(mo) if mo.isdigit() else MONTHS[mo.lower()], int(d)))
        except ValueError:
            pass
    return found


def limits(text: str) -> set[Length]:
    """Lengths of time that the text uses as a limit."""
    found = set()
    for sentence in SENTENCE.split(text):
        whole = ABOUT_A_LIMIT.search(sentence)
        found |= {
            _length(m) for m in LENGTH.finditer(sentence)
            if whole or BEFORE.search(sentence[: m.start()]) or AFTER.search(sentence[m.end() :])
        }  # fmt: skip
    return found


def unproven(text: str, proven: set[Length], known_dates: Iterable[date], today: date) -> list[str]:
    """Time limits and deadline dates in the text that didn't come from a checked source.

    `proven` holds the limits we can prove. `known_dates` are facts she gave or dates that code worked out. Any other date
    counts if it is in the future or in a sentence about a limit."""
    found = [f"{n} {unit}" for n, unit in sorted(limits(text) - proven)]
    known = {today, *known_dates}
    for sentence in SENTENCE.split(text):
        about = ABOUT_A_LIMIT.search(sentence)
        found += [f"{d:%d %B %Y}" for d in sorted(dates(sentence) - known) if d > today or about]
    return found


def remove_unproven(text: str, proven: set[Length], known_dates: Iterable[date], today: date) -> tuple[str, list[str]]:
    """The text without the sentences that give an unproven limit, and what was removed."""
    known, kept, removed = set(known_dates), [], []
    for sentence in SENTENCE.split(text):
        wrong = unproven(sentence, proven, known, today)
        removed += wrong
        if not wrong:
            kept.append(sentence)
    return " ".join(kept).strip() if removed else text, removed
