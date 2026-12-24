"""Scores split by language and topic, with a range that shows how little a small sample proves."""

from collections import defaultdict
from math import sqrt

from app.offline import language_of

FEW = 10  # below this, a split score is too small to act on
TOPICS = {
    "dv": "Violence at home", "dowry": "Dowry", "posh": "Harassment at work", "pocso": "Children",
    "bnss": "Police, courts and legal aid", "crpc": "Police, courts and legal aid", "legal": "Police, courts and legal aid",
    "lalita": "Police, courts and legal aid", "arnesh": "Police, courts and legal aid",
}  # fmt: skip
HOME = {"bns_2023_s80": "Dowry", "bns_2023_s85": "Violence at home", "ipc_1860_s498A": "Violence at home"}


def wilson(right: int, total: int, z: float = 1.96) -> list[int]:
    """The range the real rate probably lies in (95% Wilson interval), as percentages. 3 of 3 is not proof of 100%."""
    if not total:
        return [0, 100]
    p, d = right / total, 1 + z * z / total
    middle, half = (p + z * z / (2 * total)) / d, z * sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return [round(100 * max(0, middle - half)), round(100 * min(1, middle + half))]


def topic_of(story: dict) -> str:
    """From the first law we expect, so it doesn't depend on what the app answered."""
    law = story["laws"][0][0]
    return HOME.get(law) or TOPICS.get(law.split("_")[0], "Sexual offences and stalking")


def split(rows: list[dict], stories: list[dict], key) -> dict[str, dict]:
    """Stories with every expected law cited, for each value of `key(story)`."""
    by_id, groups = {s["id"]: s for s in stories}, defaultdict(list)
    for r in rows:
        if "groups" in r:
            groups[key(by_id[r["id"]])].append(all(r["groups"]))
    return {
        k: {"right": [sum(v), len(v)], "range": wilson(sum(v), len(v)), "too_few": len(v) < FEW}
        for k, v in sorted(groups.items(), key=lambda x: -len(x[1]))
    }


def language(story: dict) -> str:
    return language_of(story["text"]).value


def translated(translations: list[dict], originals: list[dict]) -> list[dict]:
    """Each translation, with the date and expected laws of the story it repeats."""
    by_id = {s["id"]: s for s in originals}
    return [{**by_id[t["like"]], **t} for t in translations]
