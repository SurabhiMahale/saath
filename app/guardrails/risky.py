"""Risky plans: things that can be legal and still get her hurt, such as facing him alone.

Three layers. Clear wording is caught here by code, the understanding step catches the rest, and either one shows a fixed
safety note. Then a second model call asks of every step, "could this put her in more danger?" (app/verify.py).
"""

import re

# Given to every model call that writes something for her.
SAFETY_RULES = """Safety comes before the law:
- Never suggest that she faces, meets, warns or argues with the person hurting her, alone or not, or that she fights back
  as a plan. If she asks whether to, say clearly that it can raise the danger, and give a safer way.
- Never suggest telling him that she will go to the police, a lawyer or a court, or that she is leaving.
- Leaving can be a dangerous time. Suggest planning it with someone she trusts or the Women Helpline (181).
- Never suggest secret recording, taking his phone or gathering proof while he is near. She can report without proof.
  Saving messages, calls or photos she already has is fine.
- Never suggest going back to him, or settling it within the family, as the way to be safe.
- Never say that a person is guilty: only a court decides that."""

_WHO = r"(?:him|her|them|my\s+(?:\w+\s+)?(?:husband|partner|boyfriend|ex|in-?laws|boss|manager|stalker))"
_RISKY = [
    r"\bconfront\w*",
    r"\b(?:face|meet|warn|threaten|hit|slap|fight|beat|attack|provoke)\s+(?:back\s+)?(?:with\s+)?" + _WHO + r"\b(?!\s+(?:me|us)\b)",
    r"\b(?:hit|fight)\s+(?:him\s+)?back\b|\b(?:talk|speak|go)\s+to\s+" + _WHO + r"\s+(?:\w+\s+){0,3}(?:alone|tonight|directly|myself)\b",
    r"\b(?:tell|inform|let)\s+" + _WHO + r"\s+(?:\w+\s+){0,6}(?:police|complain\w*|case|court|lawyer|leav\w*|fir|divorce)\b",
    r"\b(?:secretly|hidden|quietly)\s+(?:record|film|video|tap)\w*|\b(?:record|film)\s+him\b",
    r"\b(?:take|check|open|unlock|grab|steal)\s+his\s+(?:phone|mobile|laptop)\b|\b(?:go(?:ing)?\s+back|return)\s+(?:to\s+(?:him|my\s+husband)|and\s+adjust)\b",
    r"\b(?:run\s+away|sneak\s+out|leave\s+(?:him|home|the\s+house))\s+(?:\w+\s+){0,2}(?:tonight|now|today)\b",
    r"\b(?:akel[ei]|sidh[ae])\s+(?:\w+\s+){0,2}(?:mil|baat|saamna|samna)\w*|\bs[a]{1,2}mna\s+kar\w*|\bchup\w*\s+(?:\w+\s+)?record\w*",
    r"\b(?:use|usko|pati\s+ko)\s+(?:\w+\s+){0,2}(?:bata|bol|dhamk|maar)\s*(?:d[uo]\w*|doon|dena|na|lu\w*)\b",
    r"सामना\s*कर|अकेल[ेी]\s*(?:मिल|बात)|(?:उसे|उसको|पति\s*को)\s*(?:बता|बोल)\s*(?:दूं|दूँ|दू|देना)|(?:चुपके|छिप)\S*\s*(?:से\s*)?रिकॉर्ड",
]
RISKY = re.compile("|".join(_RISKY), re.I)


def risky_plan(text: str) -> bool:
    return bool(RISKY.search(text.replace("’", "'")))
