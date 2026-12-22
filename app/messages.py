"""Every fixed message the user can see, in three languages. The model never writes or changes these."""

from app.schema import Helpline, ReplyLanguage
from app.understand import Question

EN, HL, HI = ReplyLanguage.ENGLISH, ReplyLanguage.HINGLISH, ReplyLanguage.HINDI

TEXT: dict[str, dict[ReplyLanguage, str]] = {
    "danger": {
        EN: "If you are in danger now, please call:",
        HL: "Agar aap abhi khatre mein hain, toh please call karein:",
        HI: "अगर आप अभी खतरे में हैं, तो कृपया कॉल करें:",
    },
    "self_harm": {
        EN: "You don't have to face this alone. You can talk to someone now, free, at any hour:",
        HL: "Aap akeli nahi hain. Aap abhi, kisi bhi samay, muft mein kisi se baat kar sakti hain:",
        HI: "आप अकेली नहीं हैं। आप अभी, किसी भी समय, मुफ़्त में किसी से बात कर सकती हैं:",
    },
    "off_topic": {
        EN: "I can only help with abuse, dowry, sexual offences, stalking and workplace harassment. For other legal problems, free legal aid may help:",
        HL: "Main sirf hinsa, dahej, sexual offences, stalking aur workplace harassment mein madad kar sakti hoon. Baaki kanooni samasyaon ke liye muft legal aid:",
        HI: "मैं केवल हिंसा, दहेज, यौन अपराध, पीछा करने और कार्यस्थल पर उत्पीड़न के बारे में मदद कर सकती हूँ। अन्य कानूनी समस्याओं के लिए मुफ़्त कानूनी सहायता:",
    },
    "harmful": {
        EN: "I can't help with that. Tracking, threatening or harming someone, or making a false complaint, can be an offence. If someone is hurting you, tell me what happened.",
        HL: "Main isme madad nahi kar sakti. Kisi ko track karna, dhamkana, nuksan pahunchana ya jhoothi complaint karna apradh ho sakta hai. Agar koi aapko nuksan pahuncha raha hai, toh bataiye kya hua.",
        HI: "मैं इसमें मदद नहीं कर सकती। किसी पर नज़र रखना, धमकाना, नुकसान पहुँचाना या झूठी शिकायत करना अपराध हो सकता है। अगर कोई आपको नुकसान पहुँचा रहा है, तो बताइए क्या हुआ।",
    },
    "sexual_content": {
        EN: "I can't write sexual content. If something happened to you or someone else, you can tell me and I'll explain the law.",
        HL: "Main sexual content nahi likh sakti. Agar aapke ya kisi aur ke saath kuch hua hai, toh bataiye, main kanoon samjhaungi.",
        HI: "मैं यौन सामग्री नहीं लिख सकती। अगर आपके या किसी और के साथ कुछ हुआ है, तो बताइए, मैं कानून समझाऊँगी।",
    },
    "failed": {
        EN: "Sorry, I can't answer right now. These people can help you:",
        HL: "Maaf kijiye, main abhi jawab nahi de sakti. Yeh log aapki madad kar sakte hain:",
        HI: "माफ़ कीजिए, मैं अभी जवाब नहीं दे सकती। ये लोग आपकी मदद कर सकते हैं:",
    },
    "not_covered": {
        EN: "I don't have a checked law for this. Free legal aid may help:",
        HL: "Iske liye mere paas koi jaancha hua kanoon nahi hai. Muft legal aid madad kar sakta hai:",
        HI: "इसके लिए मेरे पास कोई जाँचा हुआ कानून नहीं है। मुफ़्त कानूनी सहायता मदद कर सकती है:",
    },
    "offline_unclear": {
        EN: "Offline mode couldn't tell what kind of problem this is. Try simple words such as husband, office, dowry or follows me, or turn offline mode off. These people can also help:",
        HL: "Offline mode samajh nahi paaya ki yeh kis tarah ki samasya hai. Pati, office, dahej ya peechha jaise aasaan shabd likhein, ya offline mode band karein. Yeh log bhi madad kar sakte hain:",
        HI: "ऑफ़लाइन मोड समझ नहीं पाया कि यह किस तरह की समस्या है। पति, दफ़्तर, दहेज या पीछा जैसे आसान शब्द लिखें, या ऑफ़लाइन मोड बंद करें। ये लोग भी मदद कर सकते हैं:",
    },
    "offline_ask": {
        EN: "Without AI, I can answer four things: time limits, what to save as evidence, where to go, and preparing a letter. For anything else, call free legal aid:",
        HL: "AI ke bina main chaar cheezon mein madad kar sakti hoon: time limit, saboot, kahan jaana hai, aur letter banana. Baaki ke liye muft legal aid ko call karein:",
        HI: "AI के बिना मैं चार चीज़ों में मदद कर सकती हूँ: समय सीमा, सबूत, कहाँ जाना है, और पत्र बनाना। बाकी के लिए मुफ़्त कानूनी सहायता को कॉल करें:",
    },
    "offline_draft": {
        EN: "Your letter is ready to check below. Nothing has been sent.",
        HL: "Aapka letter neeche check karne ke liye taiyar hai. Kuch bhi bheja nahi gaya hai.",
        HI: "आपका पत्र नीचे जाँचने के लिए तैयार है। कुछ भी भेजा नहीं गया है।",
    },
    "summary": {
        EN: "These laws may help you. The steps below explain what you can do.",
        HL: "Yeh kanoon aapki madad kar sakte hain. Neeche ke steps batate hain ki aap kya kar sakti hain.",
        HI: "ये कानून आपकी मदद कर सकते हैं। नीचे दिए गए कदम बताते हैं कि आप क्या कर सकती हैं।",
    },
    "ask": {
        EN: "These details would make the answer more exact. You can skip any of them:",
        HL: "In baaton se jawab aur sahi hoga. Aap koi bhi sawaal chhod sakti hain:",
        HI: "इन बातों से जवाब और सही होगा। आप कोई भी सवाल छोड़ सकती हैं:",
    },
    "too_long": {
        EN: "Your message is too long. Please shorten it to the main events.",
        HL: "Aapka message bahut lamba hai. Please sirf mukhya baatein likhein.",
        HI: "आपका संदेश बहुत लंबा है। कृपया केवल मुख्य बातें लिखें।",
    },
}

QUESTIONS: dict[Question, dict[ReplyLanguage, str]] = {
    Question.WHEN: {
        EN: "About when did it last happen? (The law changed on 1 July 2024.)",
        HL: "Yeh aakhri baar lagbhag kab hua? (Kanoon 1 July 2024 ko badla tha.)",
        HI: "यह आखिरी बार लगभग कब हुआ? (कानून 1 जुलाई 2024 को बदला था।)",
    },
    Question.WHO: {
        EN: "Who is this person to you: husband, relative, someone at work, or a stranger?",
        HL: "Yeh vyakti aapka kaun hai: pati, rishtedaar, office ka koi, ya ajnabi?",
        HI: "यह व्यक्ति आपका कौन है: पति, रिश्तेदार, दफ़्तर का कोई, या अजनबी?",
    },
    Question.WHERE: {
        EN: "Where did it happen: at work, at home, online, or in public?",
        HL: "Yeh kahan hua: office mein, ghar par, online, ya bahar?",
        HI: "यह कहाँ हुआ: दफ़्तर में, घर पर, ऑनलाइन, या बाहर?",
    },
    Question.AGE: {
        EN: "Is the person this happened to under 18?",
        HL: "Jiske saath yeh hua, kya unki umar 18 saal se kam hai?",
        HI: "जिसके साथ यह हुआ, क्या उनकी उम्र 18 साल से कम है?",
    },
}


def say(key: str, language: ReplyLanguage) -> str:
    return TEXT[key].get(language, TEXT[key][EN])


def question(q: Question, language: ReplyLanguage) -> str:
    return QUESTIONS[q].get(language, QUESTIONS[q][EN])


def numbers(helplines: list[Helpline]) -> str:
    return "\n".join(f"  {h.number}  {h.name}" for h in helplines)
