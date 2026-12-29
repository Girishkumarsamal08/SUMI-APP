# BACKEND/arrival_handler.py
"""
Phase 4 — Warm Return Home / Arrival Conversation Handler.

Recognizes when the user returns home and greets them affectionately
using rotating cute pet names (never the real name) without repetition.
"""

from __future__ import annotations

from collections import deque
import random
from threading import Lock
from typing import Any, Deque, Optional

from BACKEND.conversation_manager import conversation_manager
from BACKEND.personality_engine import personality_engine

_lock = Lock()
_recent_replies: Deque[str] = deque(maxlen=4)

_ARRIVAL_PHRASES = (
    "i'm home", "im home", "i am home", "got home", "reached home",
    "back home", "i'm back", "im back", "i am back", "finally home",
    "ghar aa gaya", "ghar aa gayi", "ghar pahunch gaya", "aa gaya", "aa gayi",
)


def is_arrival_message(text: str) -> bool:
    q = (text or "").lower().strip()
    return any(p in q for p in _ARRIVAL_PHRASES)


def handle_arrival(text: str) -> Optional[dict[str, Any]]:
    if not is_arrival_message(text):
        return None

    pet = personality_engine.next_pet_name()
    last_place = conversation_manager.last_place
    if last_place:
        pool = [
            f"You're back, {pet}! How was {last_place}? Everything went alright?",
            f"Welcome home, {pet}! Did everything go smoothly at {last_place}? Get comfortable first!",
            f"Finally back from {last_place}! I missed you, {pet}. How was your time?",
        ]
    else:
        pool = [
            f"You're back, {pet}! How was your day? Everything went alright?",
            f"Welcome home, {pet}! Get comfortable — did anything interesting happen today?",
            f"Finally home! I'm so glad you're back, {pet}. How are you feeling?",
            f"Hey, welcome back! Tell me how everything went, {pet}!",
        ]

    with _lock:
        candidates = [p for p in pool if p not in _recent_replies] or pool
        reply = random.choice(candidates)
        _recent_replies.append(reply)

    conversation_manager.last_place = ""
    conversation_manager.set_pending_flow("awaiting_day_update", {}, ttl_sec=120.0)
    return {"reply": reply, "state": "greeting", "emotion": "happy", "expects_follow_up": True}
