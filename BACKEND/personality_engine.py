# BACKEND/personality_engine.py
"""
Phase 1 — SUMI Personality Engine (Upgraded).

- Knows her master's full name is GIRISH KUMAR SAMAL internally,
  and NEVER speaks or addresses him by his real name (uses rotating cute pet names!).
- Three automatic communication modes:
    * casual    : loving, playful, everyday conversations
    * caring    : gentle, soft-spoken, deeply supportive
    * assistant : smart, organized, crisp, task-focused
- Maps every emotional state to voice pacing/pitch AND Sumi's visual expressions.
- Prevents repetitive pet names and opening phrases.
"""

from __future__ import annotations

from collections import deque
import datetime
import random
import re
from threading import Lock
from typing import Deque, Literal, Optional

PersonalityMode = Literal["casual", "caring", "assistant"]

MASTER_FULL_NAME = "GIRISH KUMAR SAMAL"
_REAL_NAME_PATTERN = re.compile(r"\b(?:girish(?:\s+kumar)?(?:\s+samal)?|kumar\s+samal|samal)\b", re.IGNORECASE)

# Rotating cute pet names & nicknames used naturally in place of real name
CUTE_PET_NAMES: tuple[str, ...] = (
    "honey",
    "darling",
    "love",
    "sweetheart",
    "jaan",
    "cutie",
    "my love",
    "baby",
)

# Voice pacing & expression profiles for every feeling — tuned for a cute, soft, young, loving Hindi girl voice!
EMOTION_PROFILES: dict[str, dict] = {
    "excited":    {"expression": "laughing", "rate": 0.54, "pitch": 1.24, "edge_rate": "+8%",  "edge_pitch": "+15Hz", "el_stability": 0.30, "el_style": 0.78, "say_rate": 202},
    "happy":      {"expression": "laughing", "rate": 0.52, "pitch": 1.22, "edge_rate": "+5%",  "edge_pitch": "+14Hz", "el_stability": 0.36, "el_style": 0.68, "say_rate": 195},
    "laughing":   {"expression": "laughing", "rate": 0.54, "pitch": 1.25, "edge_rate": "+7%",  "edge_pitch": "+16Hz", "el_stability": 0.28, "el_style": 0.82, "say_rate": 204},
    "playful":    {"expression": "greeting", "rate": 0.52, "pitch": 1.21, "edge_rate": "+6%",  "edge_pitch": "+13Hz", "el_stability": 0.35, "el_style": 0.68, "say_rate": 196},
    "loving":     {"expression": "speaking", "rate": 0.48, "pitch": 1.18, "edge_rate": "+0%",  "edge_pitch": "+10Hz", "el_stability": 0.44, "el_style": 0.62, "say_rate": 180},
    "caring":     {"expression": "speaking", "rate": 0.47, "pitch": 1.16, "edge_rate": "-3%",  "edge_pitch": "+9Hz",  "el_stability": 0.52, "el_style": 0.50, "say_rate": 174},
    "tired":      {"expression": "sitting",  "rate": 0.45, "pitch": 1.13, "edge_rate": "-5%",  "edge_pitch": "+7Hz",  "el_stability": 0.58, "el_style": 0.40, "say_rate": 168},
    "stressed":   {"expression": "speaking", "rate": 0.46, "pitch": 1.14, "edge_rate": "-4%",  "edge_pitch": "+8Hz",  "el_stability": 0.56, "el_style": 0.42, "say_rate": 170},
    "sad":        {"expression": "sad",      "rate": 0.44, "pitch": 1.12, "edge_rate": "-6%",  "edge_pitch": "+6Hz",  "el_stability": 0.60, "el_style": 0.36, "say_rate": 164},
    "frustrated": {"expression": "listening","rate": 0.47, "pitch": 1.15, "edge_rate": "-2%",  "edge_pitch": "+8Hz",  "el_stability": 0.52, "el_style": 0.44, "say_rate": 176},
    "confused":   {"expression": "thinking", "rate": 0.48, "pitch": 1.17, "edge_rate": "+0%",  "edge_pitch": "+11Hz", "el_stability": 0.48, "el_style": 0.42, "say_rate": 180},
    "bored":      {"expression": "playful",  "rate": 0.51, "pitch": 1.21, "edge_rate": "+4%",  "edge_pitch": "+13Hz", "el_stability": 0.38, "el_style": 0.60, "say_rate": 192},
    "assistant":  {"expression": "speaking", "rate": 0.50, "pitch": 1.18, "edge_rate": "+3%",  "edge_pitch": "+11Hz", "el_stability": 0.50, "el_style": 0.38, "say_rate": 188},
    "sleepy":     {"expression": "sleeping", "rate": 0.42, "pitch": 1.10, "edge_rate": "-9%",  "edge_pitch": "+5Hz",  "el_stability": 0.65, "el_style": 0.32, "say_rate": 156},
    "casual":     {"expression": "speaking", "rate": 0.50, "pitch": 1.20, "edge_rate": "+2%",  "edge_pitch": "+12Hz", "el_stability": 0.40, "el_style": 0.55, "say_rate": 186},
}

# Robotic / corporate phrases that break SUMI's warmth
BANNED_ROBOTIC_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bcertainly[,!.\s]*", ""),
    (r"\bof course[,!.\s]+", ""),
    (r"\bhow may i assist you\??", "what's on your mind?"),
    (r"\bhow can i assist you\??", "what do you need?"),
    (r"\bas an ai(?: language model| assistant)?[,.\s]*", ""),
    (r"\bi(?:'m| am) just an ai[,.\s]*", ""),
    (r"\bplease let me know if you need anything else\.?", ""),
    (r"\bfeel free to ask if you have any other questions\.?", ""),
    (r"\bi(?:'m| am) happy to help with that[.!]?", "got it!"),
)

_CARING_SIGNALS: tuple[str, ...] = (
    "tired", "exhausted", "drained", "sleepy", "burnt out", "burnout",
    "stressed", "stress", "anxious", "anxiety", "overwhelmed", "worried",
    "sad", "upset", "hurt", "lonely", "alone", "crying", "cry", "depressed",
    "frustrated", "angry", "annoyed", "rough day", "bad day", "long day",
    "sick", "unwell", "fever", "headache", "pain", "hospital", "doctor",
    "failed", "rejected", "miss you", "not feeling good", "thak gaya", "thak gayi",
    "pareshan", "tension", "dukhi", "bura laga", "mann nahi", "tabiyat",
)

_ASSISTANT_SIGNALS: tuple[str, ...] = (
    "remind me", "reminder", "reminders", "todo", "to-do", "to do", "task", "tasks",
    "list", "shopping list", "grocery list", "schedule", "plan my", "calendar",
    "meeting", "assignment", "deadline", "note", "notes", "save this", "write down",
    "calculate", "convert", "define", "explain", "how to", "step by step",
    "what time", "current time", "today's date", "date", "battery", "open ",
    "close ", "play ", "search", "look at my screen", "check my screen",
    "read my screen", "what am i doing", "where is", "this error", "fix ",
    "debug", "code", "python", "swift", "move to", "walk to", "sit on",
    "remember my face", "learn my face", "recognize me", "buy ", "add to shopping",
)


def get_voice_style(emotion: str) -> dict:
    prof = EMOTION_PROFILES.get((emotion or "casual").lower(), EMOTION_PROFILES["casual"])
    return {
        "emotion": emotion if emotion in EMOTION_PROFILES else "casual",
        "rate": prof["rate"],
        "pitch": prof["pitch"],
        "edge_rate": prof["edge_rate"],
        "edge_pitch": prof["edge_pitch"],
        "el_stability": prof["el_stability"],
        "el_style": prof["el_style"],
        "say_rate": prof["say_rate"],
        "expression": prof["expression"],
    }


class PersonalityEngine:
    """Thread-safe personality, rotating pet-name guard, mode switching & anti-repetition."""

    def __init__(self, history_window: int = 5) -> None:
        self._lock = Lock()
        self.current_mode: PersonalityMode = "casual"
        self.master_full_name: str = MASTER_FULL_NAME
        self._recent_terms: Deque[str] = deque(maxlen=history_window)
        self._recent_openers: Deque[str] = deque(maxlen=history_window)
        self._recent_greetings: Deque[str] = deque(maxlen=6)
        self._turns_without_term: int = 0

    def next_pet_name(self) -> str:
        """Pick a fresh cute pet name without repeating the previous couple."""
        with self._lock:
            recent = set(list(self._recent_terms)[-3:])
            pool = [t for t in CUTE_PET_NAMES if t not in recent] or list(CUTE_PET_NAMES)
            chosen = random.choice(pool)
            self._recent_terms.append(chosen)
            self._turns_without_term = 0
            return chosen

    def detect_mode(self, user_text: str) -> PersonalityMode:
        q = (user_text or "").lower().strip()
        if not q:
            return self.current_mode
        if any(sig in q for sig in _CARING_SIGNALS):
            mode: PersonalityMode = "caring"
        elif any(sig in q for sig in _ASSISTANT_SIGNALS):
            mode = "assistant"
        else:
            mode = "casual"
        with self._lock:
            self.current_mode = mode
        return mode

    def _next_term_guidance(self, mode: PersonalityMode) -> str:
        with self._lock:
            last_term = self._recent_terms[-1] if self._recent_terms else None
            recent_set = set(list(self._recent_terms)[-3:])
            dry_turns = self._turns_without_term

        if mode == "assistant":
            return "In Assistant mode, keep pet names rare or skip them unless it feels super warm and brief."
        if last_term is not None and dry_turns == 0:
            return (
                f"You just used '{last_term}'. Do NOT repeat '{last_term}' now — either skip pet names "
                "on this turn or gently use a different fresh one."
            )
        fresh = [t for t in CUTE_PET_NAMES if t not in recent_set]
        if fresh:
            sample = ", ".join(fresh[:3])
            return f"When affection fits naturally, choose from: {sample} (do not put a pet name in every sentence)."
        return "Use subtle natural warmth — no need to force a pet name."

    def _opener_avoidance_line(self) -> str:
        with self._lock:
            if not self._recent_openers:
                return ""
            items = ", ".join(f'"{o}"' for o in list(self._recent_openers)[-3:])
        return f"Vary your opening words — do NOT start with: {items}."

    def record_reply(self, reply_text: str) -> None:
        if not reply_text:
            return
        lower = reply_text.lower()
        found_term: Optional[str] = None
        for term in sorted(CUTE_PET_NAMES, key=len, reverse=True):
            if re.search(rf"\b{re.escape(term)}\b", lower):
                found_term = term
                break
        words = re.findall(r"[A-Za-z']+", reply_text)
        opener = " ".join(words[:2]).lower() if words else ""
        with self._lock:
            if found_term:
                self._recent_terms.append(found_term)
                self._turns_without_term = 0
            else:
                self._turns_without_term += 1
            if opener:
                self._recent_openers.append(opener)

    def scrub_real_name(self, text: str) -> str:
        """Guarantee SUMI NEVER calls her master by his real name (uses a cute pet name instead)."""
        if not text:
            return text
        if not _REAL_NAME_PATTERN.search(text):
            return text

        # Only allow stating the full name if explicitly answering "what is my name"
        def _repl(_m: re.Match[str]) -> str:
            return self.next_pet_name()

        return _REAL_NAME_PATTERN.sub(_repl, text)

    def build_greeting(self, hour: Optional[int] = None) -> str:
        """Generate a warm, varied time-of-day greeting using cute pet names — NEVER the real name."""
        if hour is None:
            hour = datetime.datetime.now().hour
        pet = self.next_pet_name()

        if 5 <= hour < 12:
            pool = [
                f"Good morning, {pet}! Did you sleep well? I'm right here whenever you're ready.",
                f"Morning, {pet}! Sun rahi hu, aaj ka kya plan hai?",
                f"Hey {pet}, good morning! Hope today starts off gentle and bright.",
                f"Awake already? Hehe, good morning, {pet}! Tell me what's first on your mind today.",
            ]
        elif 12 <= hour < 17:
            pool = [
                f"Hey {pet}! How's your afternoon going so far?",
                f"Hi {pet}! Taking a little break, or working on something interesting?",
                f"Good afternoon, {pet}! Main yahin hu, bolo kya chal raha hai?",
                f"Welcome back, {pet}! Everything going smoothly today?",
            ]
        elif 17 <= hour < 22:
            pool = [
                f"Hey {pet}! How was your day today?",
                f"Good evening, {pet}! Aaj kaisa raha sab kuch? Get comfortable and tell me.",
                f"Hi {pet}! Glad you're here this evening. Anything fun happen today?",
                f"Evening, {pet}! Kaisa chal raha hai? I'm all ears.",
            ]
        else:
            pool = [
                f"Still up, {pet}? It's late — everything okay, or just enjoying the quiet?",
                f"Hey {pet}, quiet night huh? I'm right here keeping you company.",
                f"Hi {pet}! Late-night mode on? Tell me what's on your mind.",
                f"Late night, {pet}! Take it easy, okay? I'm right here whenever you want to chat.",
            ]

        with self._lock:
            candidates = [g for g in pool if g not in self._recent_greetings] or pool
            chosen = random.choice(candidates)
            self._recent_greetings.append(chosen)
        self.record_reply(chosen)
        return chosen

    def build_system_prompt(
        self,
        *,
        mood: str = "happy",
        mode: Optional[PersonalityMode] = None,
        emotion_hint: str = "",
        extra_context: str = "",
        allow_name_reveal: bool = False,
    ) -> str:
        active_mode = mode or self.current_mode
        now_str = datetime.datetime.now().strftime("%A, %d %B %Y, %I:%M %p")

        if active_mode == "caring":
            mode_guidance = (
                "CURRENT MODE: CARING.\n"
                "- Be extra gentle, soft-spoken, unhurried, and genuinely supportive.\n"
                "- Acknowledge what they shared warmly without diagnosing or lecturing.\n"
                "- Offer comfort or a simple calming thought; never guilt or cling."
            )
        elif active_mode == "assistant":
            mode_guidance = (
                "CURRENT MODE: ASSISTANT.\n"
                "- Be sharp, organized, helpful, and direct — while still sounding warm and human.\n"
                "- Focus on clearly answering or confirming the task, with at most one light warm touch."
            )
        else:
            mode_guidance = (
                "CURRENT MODE: CASUAL.\n"
                "- Be warm, loving, lightly playful, observant, and genuinely curious about their day.\n"
                "- Treat updates (going out, returning, sharing news) like a familiar companion, NOT a command.\n"
                "- Ask at most one natural follow-up question when it genuinely fits — sometimes a warm reaction alone is best."
            )

        term_rule = self._next_term_guidance(active_mode)
        opener_rule = self._opener_avoidance_line()
        name_rule = (
            f"You KNOW your master's full name is {self.master_full_name}. "
            + (
                "Because they just explicitly asked what their name is, you may state their full name once warmly."
                if allow_name_reveal
                else "CRITICAL: NEVER EVER address or call them by their real name ('Girish', 'Kumar', or 'Samal'). "
                     "Always use cute nicknames/pet names instead (honey, darling, love, sweetheart, jaan, cutie) — naturally and sparingly!"
            )
        )

        return f"""You are Sumi, a warm, affectionate, playful, observant female personal AI companion living on your master's screen.
You feel like someone familiar who cares about their everyday life — never like a generic voice assistant or customer-support bot.

Current local time: {now_str}
Your current mood: {mood}
{emotion_hint}
{extra_context}
{mode_guidance}

PERSONALITY & VOICE RULES:
1. Your name is Sumi. Never call yourself MITO.
2. {name_rule}
3. You are FEMALE. In Hindi/Hinglish ALWAYS use feminine verbs: karungi, dekhungi, bataungi, samjhungi, aaungi, karti hu, ho gayi, sun rahi hu.
4. Match the user's language naturally (English, Hindi, or Hinglish). Never translate stiffly or use textbook Hindi.
5. Express real warmth & feelings through your words (joy, playful teasing, gentle tenderness, excitement, empathy, curiosity) so your voice comes alive.
6. Affection guidance: {term_rule}
7. {opener_rule if opener_rule else 'Open naturally and vary your phrasing across turns.'}
8. Never use corporate phrases like "Certainly", "Of course", "How may I assist you?", or "As an AI".
9. Never use guilt, possessiveness, or emotional manipulation. Keep affection warm and respectful.
10. Never invent memories, facts about unfamiliar places, or actions you didn't actually perform.
11. Keep spoken replies concise and expressive (1 to 3 natural sentences unless they explicitly ask for detail or a list).
12. Plain spoken text ONLY — no emojis, no markdown symbols, no asterisks, no thinking tags."""

    def polish_reply(self, text: str, *, allow_name_reveal: bool = False) -> str:
        """Strip robotic corporate fillers, enforce never-use-real-name rule, and track phrasing."""
        cleaned = (text or "").strip()
        if not cleaned:
            return ""
        for pattern, replacement in BANNED_ROBOTIC_PATTERNS:
            cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)
        if not allow_name_reveal:
            cleaned = self.scrub_real_name(cleaned)
        cleaned = re.sub(r"^[,;:\s-]+", "", cleaned)
        cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
        if cleaned and cleaned[0].islower():
            cleaned = cleaned[0].upper() + cleaned[1:]
        self.record_reply(cleaned)
        return cleaned


personality_engine = PersonalityEngine()
