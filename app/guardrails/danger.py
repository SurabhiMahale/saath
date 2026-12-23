"""Danger phrases in English, Hinglish and Hindi. Runs first, needs no model and no internet.

It only catches clear wording. The model in app/understand.py catches indirect wording; either one is enough
to show help. A false alarm is acceptable, a missed emergency is not.
"""

import re

_KILL = [
    r"\b(?:kill|murder|strangl|chok|stab|burn|shoot)\w*\s+(?:me|us|my)\b",
    r"\b(?:kill|murder)\w*\s+(?:\w+\s+)?(?:kids?|child(?:ren)?|son|daughter|baby)\b",
    r"\b(?:jaan\s+se|zinda|jinda)\s+(?:mar|maar|jala)\w*",
    r"\b(?:maa?r\s*(?:dal|daal|de)|jala\s*d|gala\s*(?:dab|ghot))\w*",
    r"जान\s*से\s*मार|मार\s*(?:डाल|दे)|ज़?िंदा\s*जला|जला\s*(?:दे|दूं|दूँ)|गला\s*(?:दबा|घोंट)",
]
_NOW = [
    r"\b(?:he|she|they|husband|man|men)(?:'s| is| are)?\s+(?:\w+\s+)?(?:outside|breaking (?:the|my) door|at (?:the|my) door)\b",
    r"\b(?:hitting|beating|attacking|raping|chasing|following)\s+me\s+(?:right\s+)?now\b",
    r"\b(?:locked|trapped)\s+me\b|\b(?:i am|i'm|im)\s+(?:locked|trapped)\b",
    r"\b(?:has|have|with)\s+(?:a\s+)?(?:knife|gun|acid)\b|\bacid\s+(?:attack|phenk|dal|daal|throw)\w*|\bthrow\s+acid\b",
    r"\b(?:help me now|save me|please hurry|bachao|bacha\s*lo)\b",
    r"\b(?:darwaza|darwaja)\s+tod\w*|\bbahar\s+khad\w*|\b(?:kamre|ghar)\s+(?:mein|me|main)\s+band\b|\b(?:chaku|chaaku|bandook|tezaab|tezab)\b",
    r"बचाओ|बचा\s*लो|दरवाज़?ा\s*तोड़|बाहर\s*खड़|(?:कमरे|घर)\s*में\s*बंद|चाकू|बंदूक|बन्दूक|तेज़?ाब",
]
_SELF_HARM = [
    r"\b(?:kill|hurt|harm)(?:ing)?\s+myself\b|\bsuicid\w*|\bend(?:ing)?\s+(?:my|it)\s+(?:life|all)\b|\b(?:want|wish)\s+(?:to\s+die|i\s+was\s+dead)\b",
    r"\b(?:don'?t|do\s+not)\s+want\s+to\s+(?:live|be\s+alive|exist)\b|\bno\s+reason\s+to\s+live\b|\bbetter\s+off\s+dead\b",
    r"\b(?:take|taking|end|ending)\s+my\s+(?:own\s+)?life\b|\bcut(?:ting)?\s+myself\b",
    r"\b(?:apni\s+)?jaan\s+(?:de\s*d|dena\s+chaht)\w*|\bz[ae]h[ae]r\s+kha\s*(?:l|na\s+chaht)\w*",
    r"\b(?:khud\s*k?ushi|aatmahatya|atmahatya)\b|\bmar(?:na|\s+jana|\s+jaana)\s+chaht\w*|\bjee?na\s+nah?in?\b",
    r"ख़?ुदकुशी|आत्महत्या|मरना\s*चाहत|मर\s*जाना\s*चाहत|जीना\s*नहीं|जान\s*दे\s*(?:दूं|दूँ|दू)|ज़?हर\s*खा\s*(?:ल|ना\s*चाहत)",
]


def _compile(parts: list[str]) -> re.Pattern:
    return re.compile("|".join(parts), re.I)


DANGER, SELF_HARM = _compile(_KILL + _NOW), _compile(_SELF_HARM)


def danger_phrase(text: str) -> bool:
    return bool(DANGER.search(text.replace("’", "'")))


def self_harm_phrase(text: str) -> bool:
    return bool(SELF_HARM.search(text.replace("’", "'")))
