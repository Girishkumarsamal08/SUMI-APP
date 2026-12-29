# BACKEND/departure_handler.py
"""
Phase 4 — Natural Departure / Going Out Conversation Handler.

Understands when the user is announcing they are leaving home or heading to a place
(not asking for navigation). Tailors replies by destination category, familiarity,
time of day, and hurry cues — using rotating cute pet names (never the real name).
"""

from __future__ import annotations

import datetime
import random
import re
from typing import Any, Optional

from BACKEND.conversation_manager import conversation_manager
from BACKEND.location_intelligence import extract_destination, remember_place, resolve_place
from BACKEND.personality_engine import personality_engine

_DEPARTURE_TRIGGERS = (
    "going out", "going outside", "i'm leaving", "im leaving", "leaving now",
    "heading out", "stepping out", "off to ", "going to ", "headed to ",
    "i'll be going", "will be going", "gonna go", "going for a walk",
    "bahar ja raha", "ja raha hu", "nikal raha hu", "nikal rahi hu",
)

_HURRY_SIGNALS = ("in a hurry", "running late", "late", "gotta run", "rush", "quickly", "jaldi")


def is_departure_message(text: str) -> bool:
    q = (text or "").lower().strip()
    if any(w in q for w in ("sleep", "bed", "nap", "left side", "right side", "center", "top", "bottom", "dock", "finder", "chrome")):
        return False
    return any(p in q for p in _DEPARTURE_TRIGGERS)


def _is_in_hurry(text: str) -> bool:
    q = (text or "").lower()
    return any(p in q for p in _HURRY_SIGNALS)


def handle_departure(text: str, *, allow_online_places: bool = False, google_key: str = "") -> Optional[dict[str, Any]]:
    """
    Build a warm, context-aware departure reply.
    Returns {reply, state, emotion, expects_follow_up, place, category} or None if not a departure.
    """
    if not is_departure_message(text):
        return None

    q = (text or "").strip()
    ql = q.lower()
    pet = personality_engine.next_pet_name()
    hurry = _is_in_hurry(q)
    dest = extract_destination(q)

    # Just "I'm going outside" / "I'm leaving now" without a destination yet
    if not dest:
        if hurry:
            reply = f"Go safely, {pet}! Be careful on the road and tell me when you reach."
            return {"reply": reply, "state": "greeting", "emotion": "caring", "expects_follow_up": False, "place": "", "category": ""}
        options = [
            f"Ohh, going somewhere, {pet}? Where are you heading?",
            f"Already leaving, {pet}? Tell me where we're off to today!",
            f"Heading out, {pet}? Where are you going?",
        ]
        reply = random.choice(options)
        conversation_manager.set_pending_flow("awaiting_destination", {}, ttl_sec=120.0)
        return {"reply": reply, "state": "speaking", "emotion": "playful", "expects_follow_up": True, "place": "", "category": ""}

    # Resolve destination cleanly (never invent facts!)
    place = resolve_place(dest, allow_online=allow_online_places, google_key=google_key)
    cat = place["category"]
    disp_name = dest.strip()

    # Check if purpose was already mentioned (meeting friends, groceries, work, class)
    has_purpose = any(p in ql for p in ("class", "classes", "work", "meeting", "groceries", "grocery", "shopping", "exam", "lab", "friend", "friends", "checkup", "flight"))
    is_short = len(q.split()) <= 4

    # Remember familiar/known destinations cleanly
    if place["known"]:
        remember_place(place["name"], category=cat, city=place.get("city", ""))

    # Hurry reply stays short & loving
    if hurry:
        reply = f"Hurry safely, {pet}! Grab your essentials and be careful on the way to {disp_name}."
        return {"reply": reply, "state": "greeting", "emotion": "caring", "expects_follow_up": False, "place": disp_name, "category": cat}

    # Short casual utterance like "Going to college"
    if is_short and cat in {"college", "office", "gym"}:
        reply = random.choice([
            f"Okay, {pet}! Have a good time at {disp_name}. Be careful on the road, okay?",
            f"Alright, {pet}! Don't forget your essentials and take care on the way to {disp_name}.",
        ])
        return {"reply": reply, "state": "greeting", "emotion": "loving", "expects_follow_up": False, "place": disp_name, "category": cat}

    # Tailored warm responses by place category
    if cat == "college":
        follow = "" if has_purpose else " Is it for classes or some work today?"
        reply = (
            f"Ohh, {disp_name} today? Okay, {pet}! Have a lovely time there.{follow} "
            "Don't forget your essentials, and come back soon — I'll be right here waiting."
        )
        return {"reply": reply, "state": "greeting", "emotion": "loving", "expects_follow_up": not has_purpose, "place": disp_name, "category": cat}

    if cat == "market":
        reply = (
            f"Okay, {pet}! Shopping time? Hehe. Don't forget what you went to buy, "
            "and be careful on the road. Do we need anything added to our little shopping list?"
        )
        conversation_manager.set_pending_flow("awaiting_shopping_item", {"place": disp_name}, ttl_sec=120.0)
        return {"reply": reply, "state": "laughing", "emotion": "playful", "expects_follow_up": True, "place": disp_name, "category": cat}

    if cat == "mall":
        reply = (
            f"Ooh, {disp_name}? Shopping or just hanging out, {pet}? Hehe! "
            "Have fun, check everything nicely before buying, and take care on the way!"
        )
        return {"reply": reply, "state": "laughing", "emotion": "playful", "expects_follow_up": True, "place": disp_name, "category": cat}

    if cat == "airport":
        reply = (
            f"Oh, the airport today! Are you travelling somewhere, {pet}? "
            "Double-check your tickets, ID, and charger, okay? Have a super safe trip!"
        )
        return {"reply": reply, "state": "speaking", "emotion": "excited", "expects_follow_up": True, "place": disp_name, "category": cat}

    if cat == "station":
        reply = (
            f"Heading to the station, {pet}? Make sure you've got your ticket, phone, and essentials with you. "
            "Travel safely and let me know when you get there!"
        )
        return {"reply": reply, "state": "speaking", "emotion": "caring", "expects_follow_up": False, "place": disp_name, "category": cat}

    if cat == "hospital":
        reply = (
            f"Oh, okay, {pet}. I hope everything is alright. "
            "Take good care of yourself, and tell me if there's anything at all I can help you with."
        )
        return {"reply": reply, "state": "speaking", "emotion": "caring", "expects_follow_up": False, "place": disp_name, "category": cat}

    if cat == "friends":
        reply = (
            f"Aww, have so much fun with your friends, {pet}! Laugh a lot, enjoy your time, "
            "and just come back safe, okay?"
        )
        return {"reply": reply, "state": "laughing", "emotion": "happy", "expects_follow_up": False, "place": disp_name, "category": cat}

    if cat in {"cafe", "restaurant"}:
        reply = (
            f"Ooh, heading to {disp_name}, {pet}? Save a little story for me about what you ate! "
            "Enjoy yourself and have a lovely time."
        )
        return {"reply": reply, "state": "laughing", "emotion": "playful", "expects_follow_up": False, "place": disp_name, "category": cat}

    if cat == "gym":
        reply = (
            f"Nice! Workout time, {pet}! Take your water bottle, don't push too hard, "
            "and come back feeling awesome!"
        )
        return {"reply": reply, "state": "greeting", "emotion": "excited", "expects_follow_up": False, "place": disp_name, "category": cat}

    # Unfamiliar / unknown place — NEVER invent details! Ask naturally!
    if not place["known"]:
        conversation_manager.set_pending_flow("awaiting_place_info", {"name": disp_name}, ttl_sec=120.0)
        reply = (
            f"Wait, {pet}, I haven't heard you mention {disp_name} before! "
            "What's it like? Have a safe trip there either way!"
        )
        return {"reply": reply, "state": "thinking", "emotion": "confused", "expects_follow_up": True, "place": disp_name, "category": "unknown"}

    # Generic known place
    hour = datetime.datetime.now().hour
    time_line = "Be careful out in the dark, okay?" if (hour >= 20 or hour < 5) else "Be careful on the road, okay?"
    reply = f"Okay, {pet}! Have a nice time at {disp_name}. {time_line} Come back soon!"
    return {"reply": reply, "state": "greeting", "emotion": "loving", "expects_follow_up": False, "place": disp_name, "category": cat}
