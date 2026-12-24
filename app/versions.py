"""Which prompts, models, laws and search settings made an answer. Saved with every trace and test result, so scores can be compared.

A version is a short hash of the content, so it changes when the content does and nobody has to remember to update it.
"""

import hashlib
from functools import lru_cache
from pathlib import Path

from app import agent, applicability, assistant, planner, search, understand, verify
from app.config import get_settings

SEARCH = {"laws": assistant.MAX_LAWS, "help_laws": assistant.HELP_LAWS, "meaning_weight": search.MEANING_WEIGHT, "candidates": search.CANDIDATES}
DATA = Path(__file__).resolve().parent.parent / "data"


def short(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def prompts() -> dict[str, str]:
    texts = {
        "understand": understand.SYSTEM, "fit": applicability.SYSTEM, "write": planner.SYSTEM, "support": verify.SUPPORT,
        "agent": agent.SYSTEM + agent.FOLLOWS, "review": verify.ANSWER,
    }  # fmt: skip
    return {name: short(text) for name, text in texts.items()}


def laws() -> str:
    files = sorted([*(DATA / "corpus").glob("*.json"), *(DATA / "rules").glob("*.json")])
    return short("".join(f.name + f.read_text(encoding="utf-8") for f in files))


@lru_cache
def release() -> dict:
    s = get_settings()
    parts = {"prompts": prompts(), "models": [s.model_primary, s.model_fast, *s.model_backups], "embedding": s.model_embedding, "laws": laws(), "search": SEARCH}
    return {"release": short(repr(parts)), **parts}
