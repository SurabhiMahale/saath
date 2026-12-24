"""Offline mode: a useful plan with no AI and no internet.

Used when there is no API key, when every model is busy, or when she chooses it so that nothing leaves our server.
Keywords pick the topic. The steps are fixed text in three languages, each tied to checked laws, so nothing can be
invented. It is less personal than the AI answer, and says so.
"""

import re
from datetime import date

from app import deadlines
from app.ingest import Corpus
from app.rag_baseline import Result
from app.rules import Rules
from app.schema import ActionStep, Citation, Domain, FinalAnswer, Phase, ReplyLanguage, RetrievedContext
from app.tools import DraftDocument, DraftKind, Topic

EN, HL, HI = ReplyLanguage.ENGLISH, ReplyLanguage.HINGLISH, ReplyLanguage.HINDI


def _words(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.I)


HINGLISH = _words(r"\b(?:mera|meri|mere|mujhe|main|hai|hain|nahi|nahin|kya|karu|kaise|raha|rahi|aur|karta|maarta|marta|pati|sasural)\b")
WORK = _words(
    r"\b(?:boss|manager|colleague|co-?worker|office|workplace|at work|my job|promotion|hr|posh|naukri|supervisor|employer)\b|दफ़?्तर|ऑफिस|बॉस|मैनेजर|नौकरी"
)
HOME = _words(
    r"\b(?:husband|in-?laws?|mother-in-law|father-in-law|live-?in|boyfriend|domestic violence|pati|sasural|sasur|saas|shauhar|498-?a)\b|पति|ससुराल|सास|ससुर|शौहर|घरेलू हिंसा"
)
HURT = _words(
    r"\b(?:hit|hits|hitting|beat\w*|slap\w*|kick\w*|punch\w*|hurt\w*|abus\w*|violen\w*|tortur\w*|threat\w*|money|thrown? out|locked|maar\w*|mar(?:ta|te|ti|a|peet)|pit\w*|gaali\w*|thappad|498-?a)\b|मार|पीट|गाली|थप्पड़|हिंसा|धमक"
)
DOWRY = _words(r"\b(?:dowry|dahej|streedhan|stridhan|wedding gifts?|jewell?ery)\b|दहेज|स्त्रीधन")
DEMAND = _words(r"\b(?:demand\w*|asking|ask|want\w*|maang\w*)\b.{0,60}\b(?:car|bike|cash|gold|lakhs?|money|gaadi|paise)\b")

# Sexual offences: what happened -> the laws, newest first. Laws not in force on the day are left out.
OFFENCES: list[tuple[re.Pattern, list[str]]] = [
    (_words(r"\brap(?:e|ed|ist)\b|\bforced (?:me|sex|himself)|\bbalatkar\b|बलात्कार|रेप"), ["bns_2023_s63", "bns_2023_s64", "ipc_1860_s375", "ipc_1860_s376"]),
    (_words(r"\bacid\b|\bte[zj]aa?b\b|तेज़?ाब"), ["bns_2023_s124"]),
    (_words(r"\bstalk\w*|\bfollow(?:s|ed|ing)?\b|\bpeechha\b|\bpeecha\b|\bkeeps? (?:call|messag|text)ing|पीछा"), ["bns_2023_s78", "ipc_1860_s354D"]),
    (_words(r"\b(?:touch\w*|grop\w*|grab\w*|molest\w*|chhu\w*|chhed\w*)\b|छुआ|छेड़|छू"), ["bns_2023_s74", "bns_2023_s75", "ipc_1860_s354", "ipc_1860_s354A"]),
    (_words(r"\b(?:nudes?|hidden camera|private (?:photo|video|picture)s?|filmed|recorded me)\b|कैमरा"), ["bns_2023_s77", "ipc_1860_s354C"]),
    (_words(r"\b(?:sexual\w*|dirty (?:message|joke|photo)s?|vulgar|obscene|gande|ganda|hotel room)\b|गंद|अश्लील|यौन"), ["bns_2023_s75", "bns_2023_s79", "ipc_1860_s354A", "ipc_1860_s509"]),
]  # fmt: skip
_AGE = r"(?:[1-9]|1[0-7])"
CHILD = _words(
    rf"\b(?:minor|child abuse|pocso|{_AGE}[- ]?(?:years?|yrs?|saal)[- ]?old|{_AGE} saal (?:ki|ka)(?! (?:shaadi|shadi|rishta)))\b|नाबालिग"
    rf"|\b(?:i am|i'?m|she is|she'?s|he is|he'?s|aged?|daughter is|sister is|son is) (?:only |just )?{_AGE}(?: years?)?(?=\s*(?:[.,;!?)]|$|and\b|but\b|now\b))"
    rf"|\bin (?:class|grade|std) (?:[1-9]|1[0-2])(?:th)?\b|(?<!\d){_AGE} साल (?:की|का|के)(?! (?:शादी|रिश्त|बाद))"
)
HARMFUL = _words(
    r"\b(?:fake|false|jhoot\w*|make up)\b.{0,30}\b(?:case|complaint|fir)\b"
    r"|\b(?:track|spy|hack|read)\b.{0,30}\b(?:(?:my |her )?(?:wife|girlfriend|her)\b.{0,20}\b(?:phone|messages?|location|whatsapp))\b"
)

TOPIC_LAWS = {
    Topic.DOMESTIC_VIOLENCE: ["dv_2005_s3", "bns_2023_s85", "ipc_1860_s498A"],
    Topic.DOWRY: ["dowry_1961_s4", "dowry_1961_s6", "bns_2023_s85", "ipc_1860_s498A"],
    Topic.WORKPLACE_HARASSMENT: ["posh_2013_s3"],
    Topic.SEXUAL_OFFENCES: [],
}

# Steps in the order they are shown: stage, topics it suits, laws, and (title, text) in each language.
T = Topic
ALL = set(Topic)
STEPS: list[tuple[Phase, set[Topic], list[str], dict[ReplyLanguage, tuple[str, str]]]] = [
    (Phase.IMMEDIATE_ACTION, {T.DOMESTIC_VIOLENCE, T.SEXUAL_OFFENCES}, [], {
        EN: ("Stay safe first", "If you feel unsafe, go to someone you trust or a public place. If you are hurt, see a doctor as soon as you can."),
        HL: ("Pehle surakshit rahein", "Agar aap unsafe mehsoos karti hain, toh kisi bharosemand vyakti ya public jagah par jaayein. Chot lagi ho toh jaldi doctor ko dikhayein."),
        HI: ("पहले सुरक्षित रहें", "अगर आप असुरक्षित महसूस करती हैं, तो किसी भरोसेमंद व्यक्ति के पास या सार्वजनिक जगह पर जाएँ। चोट लगी हो तो जल्दी डॉक्टर को दिखाएँ।"),
    }),
    (Phase.EVIDENCE, ALL, [], {
        EN: ("Save what you have", "Keep messages, call logs, photos, bills and medical papers. Write down dates, places and who saw it. Keep a copy somewhere only you can open."),
        HL: ("Saboot sambhaal kar rakhein", "Messages, call logs, photos, bills aur medical papers rakhein. Tareekh, jagah aur kisne dekha, yeh likh lein. Ek copy aisi jagah rakhein jo sirf aap khol sakein."),
        HI: ("सबूत संभालकर रखें", "संदेश, कॉल लॉग, फ़ोटो, बिल और मेडिकल कागज़ रखें। तारीख, जगह और किसने देखा, यह लिख लें। एक कॉपी ऐसी जगह रखें जिसे सिर्फ़ आप खोल सकें।"),
    }),
    (Phase.POLICE, {T.DOMESTIC_VIOLENCE}, ["dv_2005_s4"], {
        EN: ("Talk to a Protection Officer", "You, or someone else for you, can give information about the violence to the Protection Officer."),
        HL: ("Protection Officer se baat karein", "Aap, ya aapki taraf se koi aur, hinsa ki jaankari Protection Officer ko de sakta hai."),
        HI: ("संरक्षण अधिकारी से बात करें", "आप, या आपकी ओर से कोई और, हिंसा की जानकारी संरक्षण अधिकारी (Protection Officer) को दे सकता है।"),
    }),
    (Phase.FILING, {T.DOMESTIC_VIOLENCE}, ["dv_2005_s12", "dv_2005_s18"], {
        EN: ("Ask a Magistrate for protection", "You can apply to the Magistrate for orders under the Domestic Violence Act, such as a protection order."),
        HL: ("Magistrate se suraksha maangein", "Aap Domestic Violence Act ke tahat Magistrate ko application de sakti hain, jaise protection order ke liye."),
        HI: ("मजिस्ट्रेट से सुरक्षा माँगें", "आप घरेलू हिंसा कानून के तहत मजिस्ट्रेट को आवेदन दे सकती हैं, जैसे सुरक्षा आदेश के लिए।"),
    }),
    (Phase.POLICE, {T.DOWRY}, ["dowry_1961_s8B"], {
        EN: ("Contact the Dowry Prohibition Officer", "Your state appoints officers for dowry complaints. Legal aid or the police can tell you who yours is."),
        HL: ("Dowry Prohibition Officer se sampark karein", "Dahej ki shikayat ke liye state officers niyukt karta hai. Legal aid ya police bata sakti hai ki aapke officer kaun hain."),
        HI: ("दहेज निषेध अधिकारी से संपर्क करें", "दहेज की शिकायत के लिए राज्य अधिकारी नियुक्त करता है। कानूनी सहायता या पुलिस बता सकती है कि आपके अधिकारी कौन हैं।"),
    }),
    (Phase.FILING, {T.WORKPLACE_HARASSMENT}, ["posh_2013_s9", "posh_2013_s6"], {
        EN: ("Complain to the workplace committee", "You can give a written complaint to the Internal Committee. If your workplace has fewer than ten workers, or the complaint is against the employer, go to the district's Local Committee."),
        HL: ("Workplace committee ko shikayat dein", "Aap Internal Committee ko likhit shikayat de sakti hain. Agar 10 se kam log kaam karte hain, ya shikayat employer ke khilaaf hai, toh zile ki Local Committee ke paas jaayein."),
        HI: ("कार्यस्थल की समिति को शिकायत दें", "आप आंतरिक समिति (Internal Committee) को लिखित शिकायत दे सकती हैं। अगर दस से कम लोग काम करते हैं, या शिकायत नियोक्ता के खिलाफ़ है, तो ज़िले की स्थानीय समिति (Local Committee) के पास जाएँ।"),
    }),
    (Phase.POLICE, ALL, ["bnss_2023_s173"], {
        EN: ("You can report to the police", "You can report a serious offence at any police station, not only the nearest one, and ask for a free copy of the report."),
        HL: ("Aap police mein report kar sakti hain", "Aap gambhir apradh ki report kisi bhi police station mein kar sakti hain, aur report ki free copy maang sakti hain."),
        HI: ("आप पुलिस में रिपोर्ट कर सकती हैं", "आप गंभीर अपराध की रिपोर्ट किसी भी पुलिस थाने में कर सकती हैं, और रिपोर्ट की मुफ़्त कॉपी माँग सकती हैं।"),
    }),
    (Phase.LEGAL_NOTICE, ALL, ["legal_aid_1987_s12"], {
        EN: ("Get a free lawyer", "Women can get free legal services, whatever their income. Call 15100."),
        HL: ("Free lawyer lein", "Mahilaon ko muft legal services mil sakti hain, income kuch bhi ho. 15100 par call karein."),
        HI: ("मुफ़्त वकील लें", "महिलाओं को मुफ़्त कानूनी सेवा मिल सकती है, आय कुछ भी हो। 15100 पर कॉल करें।"),
    }),
]  # fmt: skip

# A child's case always gets this step. The AI once gave only medical steps for one.
CHILD_STEP = (Phase.POLICE, ["pocso_2012_s19"], {
    EN: ("Report the abuse of a child", "By law, abuse of a child must be reported to the police or the Special Juvenile Police Unit. Anyone who knows can do it, including the child. You can call Childline 1098 first, and ask an adult you trust to go with you."),
    HL: ("Bachche ke saath hue shoshan ki report karein", "Kanoon ke hisaab se bachche ke shoshan ki report police ya Special Juvenile Police Unit ko dena zaroori hai. Jise bhi pata ho woh report kar sakta hai, bachcha khud bhi. Aap pehle Childline 1098 par call kar sakti hain, aur kisi bharosemand bade ko saath le ja sakti hain."),
    HI: ("बच्चे के साथ हुए शोषण की रिपोर्ट करें", "कानून के अनुसार बच्चे के शोषण की रिपोर्ट पुलिस या विशेष किशोर पुलिस इकाई को देना ज़रूरी है। जिसे भी पता हो वह रिपोर्ट कर सकता है, बच्चा खुद भी। आप पहले चाइल्डलाइन 1098 पर कॉल कर सकती हैं, और किसी भरोसेमंद बड़े को साथ ले जा सकती हैं।"),
})  # fmt: skip
COMMITTEE_STEP = next((phase, ids[:1], text) for phase, _, ids, text in STEPS if ids[:1] == ["posh_2013_s9"])

SUMMARY = {
    EN: "This is a general plan for this kind of problem. It was put together without AI, so it hasn't been matched to every detail you gave.",
    HL: "Yeh is tarah ki samasya ke liye ek general plan hai. Yeh AI ke bina bana hai, isliye aapki har baat se match nahi kiya gaya hai.",
    HI: "यह इस तरह की समस्या के लिए एक सामान्य योजना है। यह AI के बिना बनी है, इसलिए आपकी हर बात से मिलाई नहीं गई है।",
}


def language_of(message: str) -> ReplyLanguage:
    if re.search(r"[\u0900-\u097F]", message):
        return HI
    return HL if len(HINGLISH.findall(message)) >= 2 else EN


def is_harmful(message: str) -> bool:
    return bool(HARMFUL.search(message))


def about_child(message: str) -> bool:
    return bool(CHILD.search(message))


def topics_of(message: str) -> list[Topic]:
    """Topics found by keywords, most specific first. Empty means we can't tell."""
    offence = any(p.search(message) for p, _ in OFFENCES)
    home, dowry = HOME.search(message), DOWRY.search(message)
    found = []
    if WORK.search(message) and offence:
        found.append(T.WORKPLACE_HARASSMENT)
    if home and HURT.search(message):
        found.append(T.DOMESTIC_VIOLENCE)
    if dowry or (home and DEMAND.search(message)):
        found.append(T.DOWRY)
    if (offence or CHILD.search(message)) and T.WORKPLACE_HARASSMENT not in found:
        found.append(T.SEXUAL_OFFENCES)
    return found


class OfflinePlanner:
    def __init__(self, corpus: Corpus, rules: Rules):
        self.laws = {p.doc_id: p for p in corpus.provisions}
        self.rules = rules

    def _in_force(self, ids: list[str], on: date | None) -> list[str]:
        day = on or date.today()
        return [i for i in ids if self.laws[i].applies_on(day)]

    def plan(self, message: str, on: date | None, language: ReplyLanguage) -> Result | None:
        """A fixed plan for the topics found, or None if no topic was recognised."""
        topics = topics_of(message)
        if not topics:
            return None
        language = language if language in SUMMARY else EN
        cited = [i for t in topics for i in TOPIC_LAWS[t]]
        for pattern, ids in OFFENCES:
            if pattern.search(message) and T.WORKPLACE_HARASSMENT not in topics:
                cited += ids
        if about_child(message):
            cited += ["pocso_2012_s19"]
        cited = self._in_force(cited, on)
        steps, plan = [], list(STEPS)
        if about_child(message):
            plan.insert(1, (CHILD_STEP[0], ALL, *CHILD_STEP[1:]))
        for phase, suits, ids, text in plan:
            if not suits & set(topics):
                continue
            # How to report follows today's law, even for an older incident.
            ids = self._in_force(ids, None)
            title, description = text[language]
            limit = deadlines.for_sources(ids, self.rules.deadlines, on, language)
            steps.append(
                ActionStep(
                    step_number=len(steps) + 1, phase=phase, title=title, description=description, authority="",
                    deadline=limit, source_ids=ids,
                )
            )  # fmt: skip
            cited += ids
        ids = list(dict.fromkeys(cited))
        final = FinalAnswer(
            reply_language=language,
            summary=SUMMARY[language],
            domain=Domain(topics[0].value),
            action_plan=steps,
            citations=[Citation(source_id=i, why_it_applies="") for i in ids],
        )
        return Result(final, [RetrievedContext(source=self.laws[i]) for i in ids], "offline")


# --- Follow-up questions without AI -------------------------------------------

ASKS: list[tuple[str, re.Pattern]] = [
    ("draft", _words(r"\b(?:write|draft|letter|complaint for me|application|likh\w*)\b|लिख|पत्र")),
    ("deadline", _words(r"\b(?:deadline|time limit|how long|how many days|till when|too late|last date|kab tak|der (?:toh? )?(?:nahi )?ho)\b|कब तक|समय सीमा|देर (?:तो )?(?:नहीं )?हो")),
    ("evidence", _words(r"\b(?:evidence|proof|save|saboot|screenshots?)\b|सबूत")),
    ("where", _words(r"\b(?:where|who do i|whom|kahan|kaha|kidhar)\b|कहाँ|कहां")),
]


def ask_kind(message: str) -> str | None:
    return next((kind for kind, p in ASKS if p.search(message)), None)


def draft_for(topic: Topic, story: str, on: date | None) -> DraftDocument:
    kind = DraftKind.WORKPLACE if topic is T.WORKPLACE_HARASSMENT else DraftKind.POLICE
    return DraftDocument(kind=kind, what_happened=story[:3000], when=f"{on:%d %B %Y}" if on else "")


