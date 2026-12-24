"""Hide personal details before any text leaves the server.

Numbers, emails and links follow fixed patterns, so code finds them reliably. Names don't. We catch common first names,
names after words such as "my name is" or "my husband", and names before words such as "told me". Others can be missed, so
the website must ask her not to type names. Cities, dates and amounts are kept: which law and court apply can depend on them.
"""

import re

from app.guardrails.names import ALSO_WORDS, HINDI, NAMES

_NAME = r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}"
_PEOPLE = (
    "husband|wife|mother-in-law|father-in-law|brother-in-law|sister-in-law|boyfriend|ex|boss|manager|colleague|"
    "neighbou?r|friend|uncle|cousin|brother|father|teacher|pati|sasur|saas|devar|jeth|nanad"
)
_NOT_NAMES = r"(?!(?:I|He|She|They|We|It|The|My|And|But|Is|Has|Was|Hits|Beats|Said|Please|Police|India|Hindu|Muslim|Christian)\b)"

# Words that start with a capital letter but aren't a person, in the places where a name would be.
_NOT_PEOPLE = set("""
i he she they we it you whoever whosoever article protection this that these those who everyone someone nobody no one anyone people police court judge magistrate
husband wife mother father brother sister uncle aunt aunty cousin friend boss manager owner landlord neighbour neighbor teacher doctor
lawyer officer committee company office school college hospital hr sir madam ma papa mummy mom dad bhai bhaiya didi bhabhi saas sasur
pati patni nanad devar jeth beta beti in-laws relatives men women boys girls men's and but then when if so because also now today
yesterday tomorrow later once sometimes always never already just even still only again finally instead please can could should would will
did does do has have is are was were what why how where the a an my his her their our your both all some many most few others another
monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december
whatsapp facebook instagram telegram google youtube snapchat uber ola india bharat indian hindu muslim christian sikh delhi mumbai pune
kolkata chennai bengaluru bangalore hyderabad ahmedabad jaipur lucknow nagpur indore bhopal patna surat kanpur noida gurgaon gurugram thane
section act fir ipc bns crpc posh pocso dv woh wo usne unhone maine mujhe mera mere meri aur phir lekin main hum sab koi yeh ye
""".split())
_BEFORE = "told|said|says|asked|asks|hit|hits|beat|beats|slapped|slaps|kicked|pushed|pushes|grabbed|touched|touches|followed|follows|threatened|threatens|forced|raped|called|calls|kept|keeps|started|took|came|saw|sent|wants|refused|locked|abused|molested|harassed"
_AFTER = "told|asked|with|by|against|named|married|marry"  # not "to" or "from": those are often followed by a city
_UNIT = r"(?!\s*(?:days?|weeks?|months?|years?|hours?|times?|people|persons?|lakhs?|crores?|rupees|rs|din|mahine|saal|baar|log)\b)"
_STREET = (
    r"(?:Road|Rd|Street|Marg|Nagar|Colony|Lane|Gali|Chowk|Society|Apartments?|Towers?|Enclave|Layout|Vihar|Residency|Mohalla|Extension)"
)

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
    ("address", re.compile(rf"\b(?i:flat|house|plot|door|room|makaan|makan|tower|wing|block|sector)\s+(?:[A-Z]?-?\d+[A-Za-z]?(?:/\d+)?\b{_UNIT}|[A-Z]\b(?=\s*[,.\d-]))(?:,?\s+(?:[A-Z][\w.]*\s+){{1,3}}{_STREET}\b)?")),
    ("address", re.compile(rf"\b(?:(?:[A-Z]{{1,2}}-)?\d{{1,5}}[\w/-]{{0,8}},?\s+)?(?!(?:The|A|An|My|Our|His|Her|On|In|At|Near|From|By)\s)(?:[A-Z][\w.]*\s+){{1,3}}{_STREET}\b")),
    ("pin code", re.compile(r"(?<=[a-z])\s*[-–]\s*\d{6}\b")),
    ("pin code", re.compile(r"\b(?:pin\s*(?:code)?\s*:?\s*)\d{3}\s?\d{3}\b", re.I)),
    ("name", re.compile(rf"(?i:\b(?:my name is|this is|mera naam|naam hai|name is|called|named))\s+{_NOT_NAMES}({_NAME})")),
    ("name", re.compile(rf"(?i:\b(?:my|mera|mere|meri|the)\s+(?:{_PEOPLE})),?\s+{_NOT_NAMES}({_NAME})")),
    ("name", re.compile(rf"\b(?:Mr|Mrs|Ms|Dr|Shri|Smt)\.?\s+({_NAME})")),
    ("name", re.compile(r"(?:मेरा\s+नाम)\s+(\S+(?:\s+\S+)?)(?=\s+है)")),
    ("name", re.compile(r"(?i:\bmera naam)\s+([a-z]+(?:\s+[a-z]+)?)(?=\s+hai\b)")),
]


_WORD = re.compile(r"(?<![\w@\[-])[A-Za-z]{2,}(?![\w@-])")
_SPEAKER = re.compile(rf"(?<![\w\[-])([A-Z][a-z]{{2,}})(?=\s+(?:{_BEFORE})\b)")
_SPOKEN_TO = re.compile(rf"(?<=\s)((?:{_AFTER})\s+)([A-Z][a-z]{{2,}})\b(?!\s+(?:{_STREET}|[A-Z]))")
_SURNAME = re.compile(r"\[name\]((?:\s+[A-Z][a-z]{2,}){1,2})")

_AND_NAME = re.compile(r"(\[name\]\s+(?:and|aur|&)\s+)([A-Z][a-z]{2,})\b")
_COMMON_SURNAME = re.compile(
    r"(\[name\])\s+(?:sharma|verma|gupta|singh|kumar|kumari|yadav|patel|shah|khan|ansari|sheikh|shaikh|reddy|nair|iyer|iyengar|das|dutta|"
    r"mishra|pandey|tiwari|dubey|joshi|kulkarni|patil|deshmukh|chauhan|chaudhary|thakur|jain|agarwal|aggarwal|mehta|kaur|devi|begum)\b", re.I)


def _common_names(text: str, found: list[str]) -> str:
    """Names in ordinary sentences: from a list, or by the words around them."""

    def known(m: re.Match) -> str:
        w = m.group(0)
        return "[name]" if w.lower() in NAMES or (w[0].isupper() and w.lower() in ALSO_WORDS) else w

    def surname(m: re.Match) -> str:
        rest = m.group(1).split()
        kept = next((i for i, w in enumerate(rest) if w.lower() in _NOT_PEOPLE), len(rest))
        return " ".join(["[name]", *rest[kept:]])

    before = text
    text = _WORD.sub(known, text)
    text = re.sub(r"(?<!\S)([\u0900-\u097F]+)(?=[\s,.।?!]|$)", lambda m: "[name]" if m.group(1) in HINDI else m.group(1), text)
    text = _SURNAME.sub(surname, text)
    text = _SPEAKER.sub(lambda m: m.group(0) if m.group(1).lower() in _NOT_PEOPLE else "[name]", text)
    text = _SPOKEN_TO.sub(lambda m: m.group(0) if m.group(2).lower() in _NOT_PEOPLE else m.group(1) + "[name]", text)
    text = _COMMON_SURNAME.sub(r"\1", text)
    text = _AND_NAME.sub(lambda m: m.group(0) if m.group(2).lower() in _NOT_PEOPLE else m.group(1) + "[name]", text)
    if text != before:
        found.append("name")
    return text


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
    text = _common_names(text, found)
    for name in names:  # the same name later in the story
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", "[name]", text)
    return text, sorted(set(found))
