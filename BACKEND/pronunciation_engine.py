# BACKEND/pronunciation_engine.py
"""
Pronunciation & Speech Fluency Engine for SUMI.

Teaches SUMI how every word she is about to speak is actually pronounced BEFORE
it reaches the TTS engine — without altering the readable text shown in her chat bubble!

What it fixes:
1. Acronyms & local names: ITER -> "Eye-ter", SOA -> "S-O-A", Bhubaneswar, Jagamara,
   WhatsApp, YouTube, VS Code, macOS, iOS, Wi-Fi, API, UI, etc.
2. Romanized Hinglish -> crisp Devanagari so Hindi neural voices (hi-IN-SwaraNeural)
   pronounce Hindi words fluently with a real native Indian accent instead of guessing
   broken English phonetics ("hu" -> "hew", "khol" -> "kohl", "jaan" -> "jan").
3. Expressive elongated spellings ("Heyyy", "Okayyy", "Reallyyy", "Byeee", "Hehehe")
   so TTS says them warmly instead of spelling letters out.
4. Soft breathing pauses & punctuation smoothing for loving, natural cadence.
"""

from __future__ import annotations

import re
from typing import Tuple

# English / local acronyms & tricky words -> phonetic spoken form
_ENGLISH_PRONUNCIATION_MAP: dict[str, str] = {
    "iter": "eye-ter",
    "soa": "so-ah",
    "soa university": "so-ah university",
    "siksha 'o' anusandhan": "shiksha oh anusandhaan",
    "siksha o anusandhan": "shiksha oh anusandhaan",
    "bhubaneswar": "bhubaneshwar",
    "jagamara": "jagamaraa",
    "esplanade": "esplanaade",
    "patia": "patiyaa",
    "whatsapp": "whats-app",
    "youtube": "you-tube",
    "macos": "mac O S",
    "ios": "I O S",
    "vscode": "V S code",
    "vs code": "V S code",
    "wi-fi": "why-fie",
    "wifi": "why-fie",
    "api": "A P I",
    "url": "U R L",
    "pdf": "P D F",
    "cpu": "C P U",
    "gpu": "G P U",
    "ram": "ram",
    "ui": "U I",
    "ux": "U X",
    "ai": "A I",
    "ok": "okay",
    "pls": "please",
    "plz": "please",
    "idk": "I don't know",
    "brb": "be right back",
    "tbh": "to be honest",
    "fyi": "for your information",
    "mins": "minutes",
    "min": "minute",
    "hrs": "hours",
    "hr": "hour",
    "sec": "second",
    "secs": "seconds",
    "app": "app",
    "msg": "message",
    "msgs": "messages",
    "approx": "approximately",
    "sumi": "Soomi",
}

# Expressive elongations -> natural smooth speech
_ELONGATION_MAP: tuple[tuple[str, str], ...] = (
    (r"\bhe+y+\b", "Hey"),
    (r"\bh+i+i+\b", "Hi"),
    (r"\bo+k+a+y+y*\b", "Okay"),
    (r"\by+e+a+h+h*\b", "Yeah"),
    (r"\ba+w+w+w+\b", "Aww"),
    (r"\breally+y+\b", "really"),
    (r"\bby+e+e+\b", "Bye"),
    (r"\bgood\s+morning+g+\b", "good morning"),
    (r"\b(?:he){2,}h?e*\b", "hehe"),
    (r"\b(?:ha){2,}h?a*\b", "haha"),
    (r"\bmm+m+\b", "hmm"),
    (r"\bo+h+h+\b", "oh"),
    (r"\ba+h+h+\b", "ah"),
    (r"\bso+o+o+\b", "so"),
    (r"\bplease+e+\b", "please"),
    (r"\bgirl+l+\b", "girl"),
    (r"\bcute+e+\b", "cute"),
)

# Common Romanized Hindi / Hinglish -> exact Devanagari for native Hindi fluency
_HINGLISH_TO_DEVANAGARI: dict[str, str] = {
    # Pronouns & address
    "main": "मैं",
    "mai": "मैं",
    "mein": "में",
    "mujhe": "मुझे",
    "mujko": "मुझको",
    "mujhse": "मुझसे",
    "mera": "मेरा",
    "meri": "मेरी",
    "mere": "मेरे",
    "hum": "हम",
    "humara": "हमारा",
    "humari": "हमारी",
    "tum": "तुम",
    "tumhe": "तुम्हें",
    "tumhara": "तुम्हारा",
    "tumhari": "तुम्हारी",
    "tumhare": "तुम्हारे",
    "aap": "आप",
    "aapko": "आपको",
    "aapka": "आपका",
    "aapki": "आपकी",
    "aapke": "आपके",
    "tu": "तू",
    "tera": "तेरा",
    "teri": "तेरी",
    "tere": "तेरे",
    "woh": "वो",
    "wo": "वो",
    "yeh": "ये",
    "ye": "ये",
    "unse": "उनसे",
    "unko": "उनको",
    "jaan": "जान",
    "yaar": "यार",
    "dost": "दोस्त",
    "ji": "जी",
    "bhai": "भाई",
    "baccha": "बच्चा",
    "bacha": "बच्चा",
    # Core verbs & auxiliaries
    "hai": "है",
    "hain": "हैं",
    "hu": "हूँ",
    "hoon": "हूँ",
    "hun": "हूँ",
    "ho": "हो",
    "tha": "था",
    "thi": "थी",
    "the": "थे",
    "hoga": "होगा",
    "hogi": "होगी",
    "raha": "रहा",
    "rahi": "रही",
    "rahe": "रहे",
    "kar": "कर",
    "karo": "करो",
    "karna": "करना",
    "karne": "करने",
    "karti": "करती",
    "karta": "करता",
    "karte": "करते",
    "karu": "करूँ",
    "karoon": "करूँ",
    "khol": "खोल",
    "kholo": "खोलो",
    "kholna": "खोलना",
    "band": "बंद",
    "diya": "दिया",
    "de": "दे",
    "do": "दो",
    "dena": "देना",
    "le": "ले",
    "lo": "लो",
    "lena": "लेना",
    "gayi": "गई",
    "gaya": "गया",
    "gaye": "गए",
    "aayi": "आई",
    "aaya": "आया",
    "aaye": "आए",
    "ja": "जा",
    "jao": "जाओ",
    "jana": "जाना",
    "jaane": "जाने",
    "aa": "आ",
    "aao": "आओ",
    "aana": "आना",
    "suno": "सुनो",
    "sun": "सुन",
    "batao": "बताओ",
    "bata": "बता",
    "batana": "बताना",
    "bolo": "बोलो",
    "bol": "बोल",
    "bolna": "बोलना",
    "bola": "बोला",
    "baith": "बैठ",
    "baitho": "बैठो",
    "baithna": "बैठना",
    "so": "सो",
    "sojao": "सो जाओ",
    "utho": "उठो",
    "uth": "उठ",
    "chala": "चला",
    "chalo": "चलो",
    "chal": "चल",
    "chalna": "चलना",
    "dekh": "देख",
    "dekho": "देखो",
    "dekhna": "देखना",
    "samajh": "समझ",
    "samjha": "समझा",
    "samjhi": "समझी",
    "mil": "मिल",
    "milte": "मिलते",
    "mila": "मिला",
    "mili": "मिली",
    "padegi": "पड़ेगी",
    "padega": "पड़ेगा",
    "sakti": "सकती",
    "sakta": "सकता",
    "sakte": "सकते",
    "chahiye": "चाहिए",
    "bhool": "भूल",
    "yaad": "याद",
    "soch": "सोच",
    "hasi": "हँसी",
    "hasna": "हँसना",
    "rakh": "रख",
    "rakho": "रखो",
    "rakhna": "रखना",
    "likhna": "लिखना",
    "likh": "लिख",
    "paya": "पाया",
    "payi": "पाई",
    "badha": "बढ़ा",
    "badhao": "बढ़ाओ",
    "lagta": "लगता",
    "lagti": "लगती",
    "laga": "लगा",
    "lagi": "लगी",
    "khila": "खिला",
    "khana": "खाना",
    "kha": "खा",
    "khao": "खाओ",
    "peena": "पीना",
    "paani": "पानी",
    "pila": "पिला",
    "thak": "थक",
    # Everyday Hindi adjectives, adverbs & connectors
    "abhi": "अभी",
    "aaj": "आज",
    "kal": "कल",
    "subah": "सुबह",
    "shaam": "शाम",
    "raat": "रात",
    "din": "दिन",
    "waqt": "वक़्त",
    "samay": "समय",
    "baje": "बजे",
    "kitne": "कितने",
    "bahut": "बहुत",
    "bohot": "बहुत",
    "thoda": "थोड़ा",
    "thodi": "थोड़ी",
    "zyada": "ज़्यादा",
    "sab": "सब",
    "kuch": "कुछ",
    "kuchh": "कुछ",
    "koi": "कोई",
    "nahi": "नहीं",
    "nahin": "नहीं",
    "na": "ना",
    "haan": "हाँ",
    "han": "हाँ",
    "ha": "हाँ",
    "accha": "अच्छा",
    "acha": "अच्छा",
    "acchi": "अच्छी",
    "achi": "अच्छी",
    "bura": "बुरा",
    "thik": "ठीक",
    "theek": "ठीक",
    "sahi": "सही",
    "galat": "गलत",
    "pyaar": "प्यार",
    "pyar": "प्यार",
    "pyaari": "प्यारी",
    "pyara": "प्यारा",
    "dil": "दिल",
    "khush": "खुश",
    "khushi": "खुशी",
    "gussa": "गुस्सा",
    "dukhi": "दुखी",
    "pareshan": "परेशान",
    "aaram": "आराम",
    "neend": "नींद",
    "jaldi": "जल्दी",
    "dheere": "धीरे",
    "turant": "तुरंत",
    "hamesha": "हमेशा",
    "kabhi": "कभी",
    "yahin": "यहीं",
    "yahan": "यहाँ",
    "wahan": "वहाँ",
    "idhar": "इधर",
    "udhar": "उधर",
    "upar": "ऊपर",
    "neeche": "नीचे",
    "ghar": "घर",
    "bahar": "बाहर",
    "andar": "अंदर",
    "paas": "पास",
    "door": "दूर",
    "kaisa": "कैसा",
    "kaisi": "कैसी",
    "kaise": "कैसे",
    "kya": "क्या",
    "kyun": "क्यों",
    "kyon": "क्यों",
    "kaha": "कहाँ",
    "kahan": "कहाँ",
    "kab": "कब",
    "kaun": "कौन",
    "kaunsa": "कौन सा",
    "kitna": "कितना",
    "kitni": "कितनी",
    "aur": "और",
    "par": "पर",
    "pe": "पे",
    "se": "से",
    "ko": "को",
    "ka": "का",
    "ki": "की",
    "ke": "के",
    "bhi": "भी",
    "toh": "तो",
    "hi": "ही",
    "bas": "बस",
    "phir": "फिर",
    "fir": "फिर",
    "lekin": "लेकिन",
    "magar": "मगर",
    "agar": "अगर",
    "jab": "जब",
    "tab": "तब",
    "ab": "अब",
    "sirf": "सिर्फ़",
    "bilkul": "बिल्कुल",
    "shayad": "शायद",
    "zaroor": "ज़रूर",
    "zaroorat": "ज़रूरत",
    "namaste": "नमस्ते",
    "shukriya": "शुक्रिया",
    "dhanyawad": "धन्यवाद",
    "alvida": "अलविदा",
    "awaz": "आवाज़",
    "kam": "कम",
    "tez": "तेज़",
    "kaam": "काम",
    "baat": "बात",
    "baatein": "बातें",
    "cheez": "चीज़",
    "mazaa": "मज़ा",
    "maza": "मज़ा",
    "sundar": "सुंदर",
    "arre": "अरे",
    "are": "अरे",
    "re": "रे",
    "o": "ओ",
    "ne": "ने",
    "itni": "इतनी",
    "itna": "इतना",
    "si": "सी",
    "sa": "सा",
    "wali": "वाली",
    "wala": "वाला",
    "wale": "वाले",
    "ghoom": "घूम",
    "apna": "अपना",
    "apni": "अपनी",
    "apne": "अपने",
    "sabse": "सबसे",
    "chalo": "चलो",
    "mann": "मन",
    "tabiyat": "तबीयत",
    "taraf": "तरफ़",
    "khabar": "ख़बर",
    "dhyan": "ध्यान",
    "khayal": "ख़याल",
    "sapna": "सपना",
    "sapne": "सपने",
    "waise": "वैसे",
    "bina": "बिना",
    "saath": "साथ",
    "sath": "साथ",
    "liye": "लिए",
    "tarah": "तरह",
    "waqt": "वक़्त",
    "chhoti": "छोटी",
    "chhota": "छोटा",
    "badi": "बड़ी",
    "bada": "बड़ा",
    "poora": "पूरा",
    "poori": "पूरी",
    "poore": "पूरे",
    "pure": "पूरे",
    "sach": "सच",
    "sacchi": "सच्ची",
    "pakka": "पक्का",
    "shayari": "शायरी",
    "kahani": "कहानी",
    "gaana": "गाना",
    "gaane": "गाने",
}

_HINDI_DETECT_WORDS = frozenset(_HINGLISH_TO_DEVANAGARI.keys()) - {
    "hi", "do", "so", "to", "a", "in", "on", "me", "my", "no", "is", "are", "the", "he", "she", "re", "o", "na", "sa", "si", "ha", "pe", "se", "ka", "ki", "ke", "ko", "ne", "ab", "ja", "aa", "de", "le", "lo", "ji", "pure",
}


def has_devanagari(text: str) -> bool:
    return bool(re.search(r"[\u0900-\u097F]", text or ""))


def is_hindi_or_hinglish(text: str) -> bool:
    """Detect Devanagari or Romanized Hindi/Hinglish accurately."""
    if not text:
        return False
    if has_devanagari(text):
        return True
    words = set(re.findall(r"\b[a-zA-Z]+\b", text.lower()))
    return len(words.intersection(_HINDI_DETECT_WORDS)) >= 2 or (
        len(words) <= 5 and len(words.intersection(_HINDI_DETECT_WORDS)) >= 1
    )


def _normalize_elongations(text: str) -> str:
    out = text
    for pat, repl in _ELONGATION_MAP:
        out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    # Collapse any remaining 3+ repeated letters (e.g. "cuteee" -> "cute")
    out = re.sub(r"([a-zA-Z])\1{2,}", r"\1\1", out)
    return out


def _apply_english_pronunciation(text: str) -> str:
    out = text
    # Longest phrases first so "soa university" runs before "soa"
    for key in sorted(_ENGLISH_PRONUNCIATION_MAP.keys(), key=len, reverse=True):
        repl = _ENGLISH_PRONUNCIATION_MAP[key]
        out = re.sub(rf"\b{re.escape(key)}\b", repl, out, flags=re.IGNORECASE)
    return out


def _convert_hinglish_tokens(text: str) -> str:
    """
    Convert Romanized Hindi words to Devanagari while keeping English words intact.
    Avoids false-converting English words like 'hi', 'do', 'so', 'are', 'the', 'he'.
    """
    ambiguous_in_english = {"hi", "do", "so", "are", "the", "a", "he", "no", "in", "on", "me", "my", "to", "o", "pure"}
    tokens = re.findall(r"[A-Za-z0-9'\u0900-\u097F-]+|[^A-Za-z0-9'\u0900-\u097F-]+", text)
    out: list[str] = []
    # Check surrounding context per token so "do" in "khol do" becomes "दो" while "do you" stays "do"
    lower_words = [t.lower() for t in tokens]
    for i, tok in enumerate(tokens):
        low = tok.lower()
        if low in _HINGLISH_TO_DEVANAGARI:
            if low in ambiguous_in_english:
                # Only convert ambiguous words when directly adjacent to a known Hindi/Devanagari word
                prev_word = lower_words[i - 2] if i >= 2 else ""
                next_word = lower_words[i + 2] if i + 2 < len(lower_words) else ""
                prev_is_hi = (prev_word in _HINDI_DETECT_WORDS) or has_devanagari(out[-2] if len(out) >= 2 else "")
                next_is_hi = next_word in _HINDI_DETECT_WORDS
                if low in {"do", "so", "re"} and (prev_is_hi or (low == "so" and next_word in {"jao", "rahi", "raha", "rahe"})):
                    out.append(_HINGLISH_TO_DEVANAGARI[low])
                elif low == "pure" and (prev_is_hi or next_word in {"din", "raat", "desktop", "ghar", "time"}):
                    out.append(_HINGLISH_TO_DEVANAGARI[low])
                elif low == "hi" and prev_is_hi and i > 0:
                    out.append(_HINGLISH_TO_DEVANAGARI[low])
                else:
                    out.append(tok)
            else:
                out.append(_HINGLISH_TO_DEVANAGARI[low])
        else:
            out.append(tok)
    return "".join(out)


def prepare_text_for_speech(text: str) -> Tuple[str, str]:
    """
    Prepare text for fluent, accurate TTS pronunciation.
    Returns (spoken_text, language_mode) where language_mode is "hindi" or "english".
    """
    raw = " ".join((text or "").split()).strip()
    if not raw:
        return ("", "english")

    is_hi = is_hindi_or_hinglish(raw)
    spoken = _normalize_elongations(raw)
    spoken = _apply_english_pronunciation(spoken)

    if is_hi:
        spoken = _convert_hinglish_tokens(spoken)
        # Keep gentle Hindi breathing pause at commas / dashes
        spoken = re.sub(r"\s*[—–]+\s*", ", ", spoken)
        return (spoken, "hindi")

    spoken = re.sub(r"\s*[—–]+\s*", ", ", spoken)
    return (spoken, "english")
