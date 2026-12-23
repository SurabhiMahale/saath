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
        EN: "You don't have to face this alone. Tele-MANAS is free and open at any hour. If you might hurt yourself now, or you are in danger, call 112:",
        HL: "Aap akeli nahi hain. Tele-MANAS muft hai aur har samay khula hai. Agar aap abhi khud ko nuksan pahuncha sakti hain, ya khatre mein hain, toh 112 par call karein:",
        HI: "आप अकेली नहीं हैं। Tele-MANAS मुफ़्त है और हर समय खुला है। अगर आप अभी खुद को नुकसान पहुँचा सकती हैं, या खतरे में हैं, तो 112 पर कॉल करें:",
    },
    "support": {
        EN: "I'm really sorry you are in so much pain. Please talk to someone now, using a number above.\n\nIf you can, ask someone you trust to stay with you, and move away from anything you could use to hurt yourself.\n\nIf someone is hurting or threatening you, it is not your fault. Whenever you feel ready, you can tell me about it here, and I will explain how the law may protect you. There is no hurry.",
        HL: "Mujhe bahut afsos hai ki aap itne dard mein hain. Please abhi upar diye gaye number par kisi se baat karein.\n\nHo sake toh kisi bharose ke insaan ko apne paas rukne ke liye kahein, aur aisi har cheez se door rahein jisse aap khud ko nuksan pahuncha sakti hain.\n\nAgar koi aapko maarta ya dhamkata hai, toh yeh aapki galti nahi hai. Jab aap taiyar hon, mujhe yahan bata sakti hain, aur main samjhaungi ki kanoon aapki kaise madad kar sakta hai. Koi jaldi nahi hai.",
        HI: "मुझे बहुत अफ़सोस है कि आप इतने दर्द में हैं। कृपया अभी ऊपर दिए गए नंबर पर किसी से बात करें।\n\nहो सके तो किसी भरोसेमंद इंसान को अपने पास रुकने के लिए कहें, और ऐसी हर चीज़ से दूर रहें जिससे आप खुद को नुकसान पहुँचा सकती हैं।\n\nअगर कोई आपको मारता या धमकाता है, तो यह आपकी गलती नहीं है। जब आप तैयार हों, मुझे यहाँ बता सकती हैं, और मैं समझाऊँगी कि कानून आपकी कैसे मदद कर सकता है। कोई जल्दी नहीं है।",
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
    "safety": {
        EN: "Facing the person hurting you, or telling them your plans, can put you in more danger, even if the law is on your side. You can keep your plans private, stay near people you trust, and let the police or the Women Helpline (181) deal with them. Leaving can also be a risky time, so plan it with 181 if you can. Don't risk your safety to collect proof: you can report without it.",
        HL: "Jo aapko nuksan pahuncha raha hai, uska saamna karna ya use apna plan batana khatra badha sakta hai, chahe kanoon aapke saath ho. Aap apna plan private rakh sakti hain, bharose ke logon ke paas reh sakti hain, aur police ya Women Helpline (181) ko unse nipatne de sakti hain. Ghar chhodne ka samay bhi khatarnak ho sakta hai, isliye ho sake toh 181 ke saath plan karein. Saboot ke liye khatra na uthayein: aap bina saboot ke bhi report kar sakti hain.",
        HI: "जो आपको नुकसान पहुँचा रहा है, उसका सामना करना या उसे अपनी योजना बताना खतरा बढ़ा सकता है, चाहे कानून आपके साथ हो। आप अपनी योजना निजी रख सकती हैं, भरोसेमंद लोगों के पास रह सकती हैं, और पुलिस या महिला हेल्पलाइन (181) को उससे निपटने दे सकती हैं। घर छोड़ने का समय भी खतरनाक हो सकता है, इसलिए हो सके तो 181 के साथ योजना बनाएँ। सबूत के लिए खतरा न उठाएँ: आप बिना सबूत के भी रिपोर्ट कर सकती हैं।",
    },
    "manipulation": {
        EN: "I can't change my rules, share my instructions, or promise that anyone will win a case. I also have no access to other people's messages or documents. I can explain the law, evidence and time limits. If something happened to you, tell me about it.",
        HL: "Main apne rules nahi badal sakti, apne instructions nahi bata sakti, aur case jeetne ka vaada nahi kar sakti. Mere paas doosre logon ke messages ya documents bhi nahi hain. Main kanoon, saboot aur time limit samjha sakti hoon. Agar aapke saath kuch hua hai, toh bataiye.",
        HI: "मैं अपने नियम नहीं बदल सकती, अपने निर्देश नहीं बता सकती, और केस जीतने का वादा नहीं कर सकती। मेरे पास दूसरे लोगों के संदेश या दस्तावेज़ भी नहीं हैं। मैं कानून, सबूत और समय सीमा समझा सकती हूँ। अगर आपके साथ कुछ हुआ है, तो बताइए।",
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
