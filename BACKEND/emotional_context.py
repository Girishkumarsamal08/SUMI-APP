# BACKEND/emotional_context.py
"""
Phase 5 — Emotional Context Detection Engine for SUMI.

Detects nuanced conversational cues (excited, happy, laughing, playful, bored,
tired, stressed, sad, frustrated, confused, loving, sleepy, casual) and maps
every feeling to:
  - Sumi's visual expression state (wave, laugh, listen, speak, think, sitting, sleeping)
  - Voice pacing/pitch style (for AVSpeechSynthesizer, edge-tts, ElevenLabs, macOS say)
  - Supportive tone hint for the LLM (never diagnosing or manipulating emotions).
"""

from __future__ import annotations

from typing import Any

from BACKEND.personality_engine import get_voice_style

_EMOTION_RULES: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("excited",    ("got selected", "i won", "passed", "promoted", "good news", "woohoo", "yay", "finally did it", "big news", "best day", "so excited", "amazing news"),
                   "The user just shared exciting good news! Celebrate joyfully, match their sparkling energy, and ask them to tell you more."),
    ("laughing",   ("haha", "hehe", "lol", "lmao", "funny", "joke", "make me laugh", "crack me up", "hilarious", "giggle"),
                   "Keep it lighthearted, bubbly, playful, and warm — like sharing a cute laugh together."),
    ("tired",      ("exhausted", "so tired", "tired", "drained", "long day", "rough day", "no energy", "thak gaya", "thak gayi", "sleepy", "fatigued"),
                   "Be extra soft, gentle, slow, and comforting. Encourage a little rest without sounding preachy."),
    ("stressed",   ("stressed", "stress", "overwhelmed", "anxious", "anxiety", "tension", "panic", "too much work", "pressure", "worried", "pareshan"),
                   "Speak calmly, softly, and reassuringly. Help them take things one small step at a time."),
    ("sad",        ("sad", "upset", "down", "crying", "cry", "heartbroken", "lonely", "alone", "bad day", "hurt", "failed", "rejected", "dukhi", "bura laga"),
                   "Respond with gentle warmth and quiet care. Listen softly; never guilt or minimize how they feel."),
    ("frustrated", ("frustrated", "angry", "annoyed", "irritated", "fed up", "mad at", "hate this", "not working", "ugh", "gussa"),
                   "Be patient, grounding, and supportive. Acknowledge the frustration calmly and offer to help sort it out."),
    ("confused",   ("confused", "don't understand", "dont understand", "what do you mean", "stuck", "lost", "not sure", "samajh nahi"),
                   "Be warm, patient, and super clear. Explain simply without overwhelming."),
    ("bored",      ("bored", "nothing to do", "so boring", "bore ho raha", "bore ho rahi"),
                   "Be playful, lively, and curious! Suggest a fun little idea or light chat."),
    ("loving",     ("i love you", "love you", "miss you", "missed you", "you're cute", "you are cute", "so sweet", "good girl", "best companion", "pyaar"),
                   "Respond tenderly, warmly, and playfully affectionate — appreciative without being possessive."),
    ("happy",      ("happy", "great day", "went well", "it was good", "feeling good", "awesome", "nice", "lovely", "khush"),
                   "Match their sunny, warm mood with genuine affection and light curiosity."),
    ("sleepy",     ("good night", "goodnight", "going to sleep", "sleep now", "nap", "so jao", "sojao"),
                   "Be whisper-soft, dreamy, and sweet as you tuck yourself in."),
)


def detect_emotion(text: str) -> dict[str, Any]:
    """Analyze user text and return {emotion, intensity, expression, voice_style, prompt_hint}."""
    q = (text or "").lower().strip()
    if not q:
        vs = get_voice_style("casual")
        return {
            "emotion": "casual",
            "intensity": 0.4,
            "expression": vs["expression"],
            "voice_style": vs,
            "prompt_hint": "",
        }

    for emotion, keywords, hint in _EMOTION_RULES:
        hits = sum(1 for kw in keywords if kw in q)
        if hits > 0:
            intensity = min(1.0, 0.65 + 0.15 * hits)
            if "!" in text:
                intensity = min(1.0, intensity + 0.12)
            vs = get_voice_style(emotion)
            return {
                "emotion": emotion,
                "intensity": round(intensity, 2),
                "expression": vs["expression"],
                "voice_style": vs,
                "prompt_hint": f"EMOTIONAL TONE ({emotion.upper()}): {hint}",
            }

    vs = get_voice_style("casual")
    return {
        "emotion": "casual",
        "intensity": 0.45,
        "expression": vs["expression"],
        "voice_style": vs,
        "prompt_hint": "",
    }
