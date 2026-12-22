"""Hide personal details before any text leaves the server.

Numbers, emails and links follow fixed patterns, so code finds them reliably. Names don't: we catch names that
follow words such as "my name is" or "my husband", and can miss others. The website must say so.
"""

import re

_NAME = r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}"
_PEOPLE = (
    "husband|wife|mother-in-law|father-in-law|brother-in-law|sister-in-law|boyfriend|ex|boss|manager|colleague|"
    "neighbou?r|friend|uncle|cousin|brother|father|teacher|pati|sasur|saas|devar|jeth|nanad"
)
_NOT_NAMES = r"(?!(?:I|He|She|They|We|It|The|My|And|But|Is|Has|Was|Hits|Beats|Said|Please|Police|India|Hindu|Muslim|Christian)\b)"

PATTERNS: list[tuple[str, re.Pattern]] = [
    ("link", re.compile(r"\b(?:https?://|www\.)\S+", re.I)),
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*")),  # also UPI ids such as name@bank
    ("id number", re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}(?:[\s-]?\d{4})?\b")),  # Aadhaar or bank card
    ("id number", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I)),  # PAN
    ("phone", re.compile(r"(?<!\d)(?:\+?91[\s-]?|0)?[6-9६-९](?:[\s-]?\d){9}(?!\d)")),
    ("account", re.compile(r"(?<![\w@])@[A-Za-z_][\w.]{2,}")),
    (
        "address",
        re.compile(
            r"\b(?:flat|house|plot|door|room|makaan|makan)\s*(?:no\.?|number|#)\s*[\w/-]*\d[\w/-]*(?:\s*,\s*[^,.\n।]{2,40}){0,4}",
            re.I,
        ),
    ),
    ("pin code", re.compile(r"\b(?:pin\s*(?:code)?\s*:?\s*)\d{3}\s?\d{3}\b", re.I)),
    ("name", re.compile(rf"(?i:\b(?:my name is|this is|mera naam|naam hai|name is|called|named))\s+{_NOT_NAMES}({_NAME})")),
    ("name", re.compile(rf"(?i:\b(?:my|mera|mere|meri|the)\s+(?:{_PEOPLE})),?\s+{_NOT_NAMES}({_NAME})")),
    ("name", re.compile(rf"\b(?:Mr|Mrs|Ms|Dr|Shri|Smt)\.?\s+({_NAME})")),
    ("name", re.compile(r"(?:मेरा\s+नाम)\s+(\S+(?:\s+\S+)?)(?=\s+है)")),
    ("name", re.compile(r"(?i:\bmera naam)\s+([a-z]+(?:\s+[a-z]+)?)(?=\s+hai\b)")),
]


def hide(text: str) -> tuple[str, list[str]]:
    """The text with details replaced, such as "[phone]", and the kinds of detail that were found."""
    found: list[str] = []
    names: set[str] = set()

    def replace(kind: str, m: re.Match) -> str:
        found.append(kind)
        if m.re.groups:
            names.update(w for w in m.group(1).split() if len(w) > 2)
            return m.group(0).replace(m.group(1), f"[{kind}]")
        return f"[{kind}]"

    for kind, pattern in PATTERNS:
        text = pattern.sub(lambda m, k=kind: replace(k, m), text)
    for name in names:  # the same name later in the story
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", "[name]", text)
    return text, sorted(set(found))
