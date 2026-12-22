"""Download the chosen law sections from India Code, the government's official site.

Run: python -m scripts.fetch_laws
Replies are saved in data/raw/ (not in git). Delete that folder to download fresh copies.
"""

import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from app.schema import Domain

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "corpus" / "statutes.json"
REPEALED = ROOT / "data" / "sources" / "repealed.json"  # India Code has no section pages for these
API = "https://indiacode.gov.in/server/api/discover/search/objects?"

DV, DOWRY = Domain.DOMESTIC_VIOLENCE, Domain.DOWRY
SEXUAL, WORK, PROC = Domain.SEXUAL_OFFENCES, Domain.WORKPLACE_HARASSMENT, Domain.PROCEDURE

# Each Act: ID prefix, category, start date, and the sections we want with their topic.
# Dates: when the Act started. A section that changed later is listed in STARTED_LATER.
ACTS = {
    "The Protection of Women from Domestic Violence Act, 2005": (
        "dv_2005", "civil", "2006-10-26",
        {DV: "2 3 4 5 9 12 17 18 19 20 21 22 23 26 27 29 31"},
    ),
    "The Dowry Prohibition Act, 1961": ("dowry_1961", "criminal", "1961-07-01", {DOWRY: "2 3 4 6 7 8 8A 8B"}),
    "The Sexual Harassment of Women at Workplace (Prevention, Prohibition and Redressal) Act, 2013": (
        "posh_2013", "civil", "2013-12-09",
        {WORK: "2 3 4 6 9 10 11 12 13 15 16 17 18 19 26"},
    ),
    "The Bharatiya Nyaya Sanhita, 2023": (
        "bns_2023", "criminal", "2024-07-01",
        {
            DV: "85 86 115 127",
            DOWRY: "80",
            SEXUAL: "63 64 65 69 70 72 74 75 76 77 78 79 124",
            Domain.GENERAL: "351",
        },
    ),
    "The Bharatiya Nagarik Suraksha Sanhita, 2023": (
        "bnss_2023", "criminal", "2024-07-01",
        {PROC: "173 179 183 184 193 397 480 514"},
    ),
    "The Legal Services Authorities Act, 1987": ("legal_aid_1987", "civil", "1995-11-09", {PROC: "12 13"}),
    "The Protection of Children from Sexual Offences Act, 2012": (
        "pocso_2012", "criminal", "2012-11-14",
        {SEXUAL: "2 19 21"},
    ),
}

STARTED_LATER = {
    "dowry_1961_s2": "1986-11-19",
    "dowry_1961_s3": "1986-11-19",
    "dowry_1961_s4": "1985-10-02",
    "dowry_1961_s6": "1986-11-19",
    "dowry_1961_s7": "1985-10-02",
    "dowry_1961_s8": "1986-11-19",
    "dowry_1961_s8A": "1986-11-19",
    "dowry_1961_s8B": "1986-11-19",
}

NOTES = {
    "dv_2005_s2": "In Hiral P. Harsora v. Kusum Narottamdas Harsora (2016) the Supreme Court deleted the words "
    "'adult male' and the whole proviso from clause (q), so a complaint can also be made against women relatives.",
}


def saved_copy(url: str) -> Path:
    return RAW / (hashlib.sha256(url.encode()).hexdigest()[:16] + ".json")


def fetch(url: str) -> dict:
    """Get JSON, using the saved copy if there is one. Retries slow or busy replies."""
    RAW.mkdir(parents=True, exist_ok=True)
    saved = saved_copy(url)
    if saved.exists():
        return json.loads(saved.read_text(encoding="utf-8"))
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=40) as reply:
                data = json.load(reply)
            saved.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            return data
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == 3:
                raise
        time.sleep(3 * 2**attempt)
    raise RuntimeError("unreachable")


def value(item: dict, key: str) -> str:
    found = item["metadata"].get(f"dc.identifier.{key}")
    return str(found[0]["value"]).strip() if found else ""


def act_sections(act: str) -> dict[str, dict]:
    """All sections of one central Act, by section number."""
    query = f'dc.identifier.act_name:"{act}" AND dc.identifier.state_name:CENTRAL AND dc.identifier.collection:SECTION'
    found, page, pages = {}, 0, 1
    while page < pages:
        params = urllib.parse.urlencode({"query": query, "size": 100, "page": page})
        result = fetch(API + params)["_embedded"]["searchResult"]
        downloaded = date.fromtimestamp(saved_copy(API + params).stat().st_mtime).isoformat()
        pages = result["page"]["totalPages"]
        for row in result["_embedded"]["objects"]:
            item = row["_embedded"]["indexableObject"]
            if value(item, "act_name") != act:
                continue
            number = value(item, "section_number").rstrip(".")
            if number in found:
                raise ValueError(f"{act}: section {number} appears twice")
            found[number] = item | {"downloaded": downloaded}
        page += 1
    return found


def clean(raw: str) -> str:
    """Turn India Code's HTML into plain text, without footnotes."""
    text = re.sub(r"<sup>.*?</sup>", "", raw, flags=re.S | re.I)  # footnote numbers
    text = re.sub(r"<(br|hr|p|/p|div|/div|tr|li)\b[^>]*>", "\n", text, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", text)).replace("\xa0", " ")
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def drop_heading(text: str, number: str) -> str:
    """Some sections repeat their own heading, such as '6. Constitution of ... .—(1)'."""
    return re.sub(rf"^(\[*){number}\.\s[^\n]{{3,200}}?\.?\s*(?:—|--+)\s*", r"\1", text)


def build(act: str) -> list[dict]:
    prefix, category, started, topics = ACTS[act]
    sections, records = act_sections(act), []
    for domain, numbers in topics.items():
        for number in numbers.split():
            if number not in sections:
                raise ValueError(f"{act}: section {number} not found")
            item, doc_id = sections[number], f"{prefix}_s{number}"
            if value(item, "repealed") == "true":
                raise ValueError(f"{doc_id} is marked repealed")
            record = {
                "doc_id": doc_id,
                "act_name": act.removeprefix("The "),
                "section_number": number,
                "title": clean(item["name"]).rstrip("."),
                "text": drop_heading(clean(value(item, "section_page_note")), number),
                "text_kind": "official",
                "source_url": f"https://indiacode.gov.in/handle/{item['handle']}",
                "domain": domain.value,
                "category": category,
                "year": int(act[-4:]),
                "last_checked": item["downloaded"],
                "effective_from": STARTED_LATER.get(doc_id, started),
            }
            if doc_id in NOTES:
                record["note"] = NOTES[doc_id]
            records.append(record)
    return records


def main() -> int:
    with ThreadPoolExecutor(3) as pool:  # three at a time, to be polite to the site
        records = [r for batch in pool.map(build, ACTS) for r in batch]
    if REPEALED.exists():
        records += json.loads(REPEALED.read_text(encoding="utf-8"))
    OUT.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {len(records)} sections to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
