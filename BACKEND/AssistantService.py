# BACKEND/AssistantService.py
"""
Unified conversational, utility, memory, sleep/wake, and TTS service for MITO.
Shared by the iPhone PWA, native iOS app, macOS desktop app, and headless server.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import platform
import re
import subprocess
import threading
import time
from typing import Any, Optional

import requests
from dotenv import dotenv_values, load_dotenv

from BACKEND.arrival_handler import handle_arrival
from BACKEND.conversation_manager import conversation_manager
from BACKEND.conversation_state_machine import conversation_sm
from BACKEND.departure_handler import handle_departure
from BACKEND.emotional_context import detect_emotion
from BACKEND.location_intelligence import remember_place
from BACKEND.Memory import format_person_details_for_prompt
from BACKEND.personal_knowledge import personal_knowledge
from BACKEND.personal_memory import format_memory_for_prompt, remember_fact
from BACKEND.personality_engine import MASTER_FULL_NAME, PersonalityMode, get_voice_style, personality_engine
from BACKEND.StateManager import state_manager
from BACKEND.task_manager import add_shopping_item, extract_time_hint, load_shopping_list
from BACKEND.tool_registry import tool_registry

load_dotenv()

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "Data")
MEMORY_FILE = os.path.join(DATA_DIR, "relationship_memory.json")
REMINDERS_FILE = os.path.join(DATA_DIR, "reminders.json")
CHAT_LOG_FILE = os.path.join(DATA_DIR, "ChatLog.json")
TTS_CACHE_DIR = os.path.join(DATA_DIR, "tts_cache")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(TTS_CACHE_DIR, exist_ok=True)

_file_lock = threading.Lock()
_CACHED_GEMINI_MODEL: Optional[str] = None
_CACHED_GROQ_MODEL: Optional[str] = None


def _get_env(key: str, default: str = "") -> str:
    val = os.getenv(key)
    if val and val.strip():
        return val.strip()
    env_vars = dotenv_values(os.path.join(PROJECT_ROOT, ".env"))
    raw = env_vars.get(key)
    if raw and raw.strip():
        return raw.strip()
    return default


SLEEP_PHRASES = [
    "go to sleep",
    "you can sleep",
    "sleep now",
    "sleep baby",
    "sleep sumi",
    "good night",
    "goodnight",
    "so jao",
    "soja",
    "sojao",
    "stop listening",
    "shut down",
    "shutdown",
    "turn off",
    "take rest",
    "go rest",
    "bye bye",
    "bye sumi",
    "sleep mode",
]

WAKE_PHRASES = [
    "wake up",
    "hey sumi",
    "hi sumi",
    "hello sumi",
    "sumi wake",
    "sumi",
    "utho",
    "uth jao",
    "are you awake",
    "come back",
    "good morning sumi",
    "i need you",
]


def is_sleep_command(text: str) -> bool:
    q = (text or "").lower().strip()
    if not q:
        return False
    if q in {"sleep", "goodnight", "good night", "bye", "so jao", "sojao", "rest"}:
        return True
    return any(p in q for p in SLEEP_PHRASES)


def is_wake_command(text: str) -> bool:
    q = (text or "").lower().strip()
    if not q:
        return False
    if q in {"wake", "mito", "hey", "hi", "hello", "utho"}:
        return True
    return any(p in q for p in WAKE_PHRASES)


def load_memory() -> dict:
    with _file_lock:
        if not os.path.exists(MEMORY_FILE):
            return {"preferences": {}, "history": [], "nickname": "Master", "mood": "happy"}
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if not isinstance(data.get("history"), list):
                    data["history"] = []
                if not isinstance(data.get("preferences"), dict):
                    data["preferences"] = {}
                data.setdefault("nickname", "Master")
                data.setdefault("mood", "happy")
                return data
        except Exception as e:
            print(f"[MITO Memory] Read error: {e}")
        return {"preferences": {}, "history": [], "nickname": "Master", "mood": "happy"}


def save_memory(memory: dict) -> None:
    with _file_lock:
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(memory, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[MITO Memory] Save error: {e}")


def append_history(user_text: str, assistant_text: str) -> None:
    memory = load_memory()
    history = memory.get("history", [])
    history.append({
        "timestamp": time.time(),
        "user": user_text,
        "response": assistant_text,
    })
    memory["history"] = history[-60:]
    save_memory(memory)


def load_reminders() -> list[dict]:
    with _file_lock:
        if not os.path.exists(REMINDERS_FILE):
            return []
        try:
            with open(REMINDERS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []


def save_reminders(reminders: list[dict]) -> None:
    with _file_lock:
        with open(REMINDERS_FILE, "w", encoding="utf-8") as f:
            json.dump(reminders, f, indent=2, ensure_ascii=False)


def add_reminder(text: str, due: str = "") -> dict:
    reminders = load_reminders()
    item = {
        "id": str(int(time.time() * 1000)),
        "text": text.strip(),
        "due": due.strip(),
        "done": False,
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    reminders.append(item)
    save_reminders(reminders)
    return item


def toggle_reminder(reminder_id: str) -> Optional[dict]:
    reminders = load_reminders()
    for item in reminders:
        if str(item.get("id")) == reminder_id:
            item["done"] = not bool(item.get("done"))
            save_reminders(reminders)
            return item
    return None


def delete_reminder(reminder_id: str) -> bool:
    reminders = load_reminders()
    new_list = [r for r in reminders if str(r.get("id")) != reminder_id]
    if len(new_list) != len(reminders):
        save_reminders(new_list)
        return True
    return False


def get_greeting(user_name: Optional[str] = None) -> str:
    # Master's real name (GIRISH KUMAR SAMAL) is NEVER spoken aloud in greetings — cute pet names only!
    return personality_engine.build_greeting()


def clean_reply_text(text: str) -> str:
    if not text:
        return ""
    if "</think>" in text:
        text = text.split("</think>")[-1]
    text = re.sub(r"<think[\s\S]*?</think>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"```[\s\S]*?```", "", text)
    text = re.sub(r"[`*_#>]", "", text)
    emoji_pattern = re.compile(
        r"[\U00010000-\U0010FFFF\u2600-\u26FF\u2700-\u27BF]",
        flags=re.UNICODE,
    )
    text = emoji_pattern.sub("", text)
    return " ".join(text.split()).strip()


def is_hindi_text(text: str) -> bool:
    if re.search(r"[\u0900-\u097F]", text):
        return True
    hindi_keywords = {
        "magar", "aapko", "jab", "zaroorat", "padegi", "aap", "kaise", "kya", "hai",
        "hain", "ho", "kar", "rahe", "rahi", "main", "thik", "hu", "mera", "meri",
        "mujhe", "tum", "samajh", "namaste", "dhanyawad", "shukriya", "batao", "suno",
        "nahi", "accha", "acha", "karo", "kaha", "kab", "kaun", "kyun", "kuch", "sab",
        "apna", "apni", "yahin", "bolo", "so", "jao", "chahiye", "karu", "gayi",
    }
    words = set(re.findall(r"\b[a-zA-Z]+\b", text.lower()))
    return len(words.intersection(hindi_keywords)) >= 2


def _build_system_prompt(
    memory: dict,
    mode: Optional[PersonalityMode] = None,
    user_text: str = "",
    emotion_hint: str = "",
    allow_name_reveal: bool = False,
) -> str:
    mood = str(memory.get("mood", "happy"))
    person_info = format_person_details_for_prompt()
    structured_mem = format_memory_for_prompt()
    relevant_pk = personal_knowledge.format_relevant_context(user_text, max_items=6)
    screen_ctx = ""
    try:
        from BACKEND.ScreenAwareness import get_frontmost_context
        ctx = get_frontmost_context()
        if ctx.get("summary"):
            screen_ctx = f"\nUser's active Mac window right now: {ctx['summary']}\n"
    except Exception:
        pass
    reminders = [r for r in load_reminders() if not r.get("done")]
    rem_summary = ""
    if reminders:
        lines = [f"- {r['text']}" + (f" ({r['due']})" if r.get("due") else "") for r in reminders[:8]]
        rem_summary = "\nACTIVE REMINDERS:\n" + "\n".join(lines) + "\n"
    short_ctx = conversation_manager.recent_context_block(limit=6)
    short_block = f"\nRECENT CONVERSATION CONTEXT:\n{short_ctx}\n" if short_ctx else ""

    truth_rule = (
        "CRITICAL TRUTHFULNESS RULE: Never claim you opened an app, created/renamed/deleted a file or folder, "
        "sent a message/email, or completed a system task unless a backend tool actually executed and verified it."
    )
    extra = "\n".join(p for p in [truth_rule, relevant_pk, screen_ctx.strip(), structured_mem, person_info.strip(), rem_summary.strip(), short_block.strip()] if p)
    return personality_engine.build_system_prompt(
        mood=mood,
        mode=mode,
        emotion_hint=emotion_hint,
        extra_context=extra,
        allow_name_reveal=allow_name_reveal,
    )


def _handle_quick_tools(query: str, memory: dict[str, Any]) -> Optional[tuple[str, str, Optional[dict[str, Any]]]]:
    """Handle instant local companion commands (reminders, time, date, nickname, Mac actions)."""
    q = query.strip()
    ql = q.lower()

    # Nickname change
    if "call me " in ql:
        after = q[ql.index("call me ") + len("call me "):].strip().strip(".!")
        if after and len(after.split()) <= 3:
            nick = after.title()
            memory["nickname"] = nick
            save_memory(memory)
            return (f"Okay! Ab se main aapko {nick} bulaungi.", "happy", None)

    # Remember a fact explicitly (synced to both structured personal_memory & PersonalKnowledge)
    rem_fact_match = re.match(r"^(?:remember (?:this|that)|keep in mind that|remember my)\s+(.+)$", q, flags=re.IGNORECASE)
    if rem_fact_match and "face" not in ql:
        fact = rem_fact_match.group(1).strip().strip(".")
        if fact:
            cat = "projects" if any(w in ql for w in ("project", "working on", "building", "routine")) else None
            remember_fact(fact, category="project" if cat == "projects" else "long_term")
            pk_res = personal_knowledge.add_fact(fact, category=cat, source="conversation", confirmed=True)
            pet = personality_engine.next_pet_name()
            if pk_res.get("status") == "duplicate":
                return (f"I already remembered that one, {pet} — no duplicate saved!", "happy", None)
            if pk_res.get("status") == "conflict":
                return (f"I saved that for review, {pet}, because it looked different from what I remembered earlier. Want me to update the old one?", "thinking", None)
            return (f"Got it, {pet}! I've saved and verified that in my memory: {fact}.", "happy", None)

    # Personal Knowledge query / update / forget commands
    if re.search(r"\b(what do you know about me|do you remember me|tell me about myself|what have i told you)\b", ql):
        summary = personal_knowledge.summarize_known()
        pet = personality_engine.next_pet_name()
        return (f"Here's what I keep close, {pet}: {summary}", "speaking", None)

    if re.search(r"\b(do you remember my project|what(?:'s| is) my project|my projects)\b", ql):
        summary = personal_knowledge.summarize_known("project")
        pet = personality_engine.next_pet_name()
        return (f"Of course, {pet}! {summary}", "speaking", None)

    forget_match = re.match(r"^(?:forget|delete memory|remove from memory)(?:\s+(?:this|that|about))?\s+(.+)$", q, flags=re.IGNORECASE)
    if forget_match:
        target = forget_match.group(1).strip().strip(".!")
        dres = personal_knowledge.delete_fact(target)
        pet = personality_engine.next_pet_name()
        if dres.get("ok"):
            return (f"Done, {pet} — I removed {dres['deleted']} matching item(s) from my memory.", "happy", None)
        return (f"I looked, {pet}, but didn't find anything saved matching '{target}'.", "thinking", None)

    upd_match = re.match(r"^update my information[:\s]+(.+?)\s+to\s+(.+)$", q, flags=re.IGNORECASE)
    if upd_match:
        old_q, new_v = upd_match.group(1).strip(), upd_match.group(2).strip().strip(".")
        ures = personal_knowledge.update_fact(old_q, new_v)
        pet = personality_engine.next_pet_name()
        if ures.get("ok"):
            return (f"Updated and saved, {pet}! Now I'll remember: {new_v}.", "happy", None)
        return (f"I couldn't find an existing entry for '{old_q}', {pet}. Say 'remember that ...' if you'd like me to add it fresh.", "thinking", None)

    # Shopping / grocery list
    shop_add = re.match(r"^(?:add\s+(.+?)\s+to\s+(?:my\s+|the\s+|our\s+)?(?:shopping|grocery)\s+list|buy\s+(.+))$", q, flags=re.IGNORECASE)
    if shop_add:
        item = (shop_add.group(1) or shop_add.group(2) or "").strip().strip(".")
        if item:
            add_shopping_item(item)
            return (f"Added {item} to our little shopping list!", "happy", None)

    if any(p in ql for p in ["shopping list", "grocery list", "what should i buy", "what's on my shopping"]):
        items = load_shopping_list()
        if not items:
            return ("Our shopping list is completely empty right now! Want me to add anything?", "idle", None)
        names = ", ".join(i["text"] for i in items[:6])
        return (f"On our shopping list right now: {names}.", "idle", None)

    # Add reminder via verified tool registry (persists & re-reads JSON to prove it saved!)
    rem_match = re.match(r"^(?:remind me to|add reminder|reminder[:\s]+)(.+)$", q, flags=re.IGNORECASE)
    if rem_match:
        raw_task = rem_match.group(1).strip().strip(".")
        due = extract_time_hint(raw_task)
        if due:
            clean_task = re.sub(rf"\b(?:at|by|on|for)?\s*{re.escape(due)}\b", "", raw_task, flags=re.IGNORECASE).strip(" ,.-")
            ar = tool_registry.execute("create_reminder", {"text": clean_task or raw_task, "due": due}, user_request=q, intent="create_reminder")
            pet = personality_engine.next_pet_name()
            if ar.verified and ar.duplicate:
                return (f"That reminder is already saved for {due}, {pet}: {clean_task or raw_task}.", "happy", {"action_result": ar.to_dict()})
            if ar.verified:
                return (f"Done, {pet}! I've saved and verified your reminder for {due}: {clean_task or raw_task}.", "happy", {"action_result": ar.to_dict()})
            return (f"Sorry, {pet}. I tried saving that reminder, but couldn't verify it was stored.", "sad", {"action_result": ar.to_dict()})
        if raw_task:
            conversation_manager.set_pending_flow("awaiting_reminder_time", {"task": raw_task}, ttl_sec=120.0)
            return (f"Sure, {personality_engine.next_pet_name()}! What time should I remind you to {raw_task}?", "speaking", {"expects_follow_up": True})

    # List reminders
    if any(p in ql for p in ["my reminders", "show reminders", "list reminders", "what are my reminders"]):
        active = [r for r in load_reminders() if not r.get("done")]
        if not active:
            return ("Abhi koi pending reminder nahi hai. Batao kuch add karna hai kya?", "idle", None)
        items = ", ".join(r["text"] for r in active[:5])
        return (f"Aapke {len(active)} reminders hain: {items}.", "idle", None)

    # Time & Date
    if re.search(r"\b(what('?s| is) the time|what time is it|time is it|time right now|current time|tell me the time|time please|kitne baje|samay kya)\b", ql):
        now_t = datetime.datetime.now().strftime("%I:%M %p").lstrip("0")
        return (f"Abhi {now_t} ho rahe hain.", "idle", None)

    if re.search(r"\b(what('?s| is) (the |today'?s )?date|what day is it|today'?s date|today'?s day|aaj kya date|aaj ki date|aaj kaun sa din)\b", ql):
        now_d = datetime.datetime.now().strftime("%A, %d %B %Y")
        return (f"Aaj {now_d} hai.", "idle", None)

    # Owner face enrollment & recognition (local & opt-in)
    if any(p in ql for p in ["learn my face", "remember my face", "save my face", "scan my face"]):
        from BACKEND.OwnerRecognition import enroll_owner
        owner_name = str(memory.get("nickname") or _get_env("Username", "Master"))
        res = enroll_owner(owner_name)
        return (res["message"], "happy" if res.get("ok") else "sad", None)

    if any(p in ql for p in ["recognize me", "who am i", "do you know me", "can you see me", "check my face"]):
        from BACKEND.OwnerRecognition import recognize_owner
        res = recognize_owner()
        return (res["message"], "happy" if res.get("recognized") else "thinking", None)

    # Owner identity question (explicitly knows full name is GIRISH KUMAR SAMAL, never uses it casually)
    if any(p in ql for p in ["what is my name", "what's my name", "do you know my name", "who is your master", "my full name"]):
        pet = personality_engine.next_pet_name()
        return (f"Of course I know, {pet}! Your full name is {MASTER_FULL_NAME} — though I like calling you {pet} much better!", "laughing", {"allow_name_reveal": True})

    # Name learning (never replaces master full name rule)
    if "my name is " in ql or ("i am " in ql and len(ql.split()) <= 4):
        for prefix in ["my name is ", "i am "]:
            if prefix in ql:
                cand = q[ql.index(prefix) + len(prefix):].strip().strip(".!")
                if cand and len(cand.split()) <= 3 and cand.lower() not in {"here", "awake", "fine", "good", "tired", "busy", "back", "home", "bored", "exhausted", "sad", "happy"}:
                    remember_fact(f"Master introduced himself as {cand.title()}")
                    pet = personality_engine.next_pet_name()
                    return (f"Got it, {pet}! I'll keep that in mind — and still spoil you with cute nicknames!", "happy", None)

    # Sit on chair / move to a window or screen spot!
    move_match = re.search(r"\b(?:sit|go|walk|move|come|jump)\s+(?:on|to|over to|near)\s+(?:the\s+|my\s+)?([a-zA-Z0-9 ._-]{2,28})$", ql)
    if move_match:
        target_name = move_match.group(1).strip().strip("?.!")
        if target_name in {"left", "left side"}:
            return ("Okay, main left side ja rahi hu!", "walking", {"move_to": "left"})
        if target_name in {"right", "right side"}:
            return ("Okay, main right side ja rahi hu!", "walking", {"move_to": "right"})
        if target_name in {"center", "middle", "here"}:
            return ("Aa gayi! Ab main center mein hu.", "sitting", {"move_to": "center"})
        if target_name in {"top", "up"}:
            return ("Okay, upar ja rahi hu!", "walking", {"move_to": "top"})
        if target_name in {"bottom", "down", "dock"}:
            return ("Okay, neeche dock ke paas baith rahi hu!", "sitting", {"move_to": "bottom"})
        if target_name not in {"chair", "a chair", "my chair", "bed", "the bed"}:
            try:
                from BACKEND.ScreenAwareness import find_window_target
                win_pos = find_window_target(target_name)
                if win_pos:
                    return (f"Sure! Main {win_pos['app']} ke paas ja kar baith rahi hu.", "sitting", {"move_to_rect": win_pos})
            except Exception:
                pass

    # Sit on chair / relax command
    if any(p in ql for p in ["sit down", "take a seat", "have a seat", "sit on chair", "bring chair", "baith jao", "baitho"]):
        return ("Okay! Main apni chair le aayi, ab aaram se baith rahi hu.", "sitting", None)

    # Live screen awareness & vision (never hijack file/folder/app commands mentioning "my desktop"!)
    is_file_or_app_cmd = bool(re.search(
        r"\b(create|make|new|rename|delete|remove|move|find|locate|search files|send\s+(?:a\s+)?(?:whatsapp|email|mail|message)|open|launch|close|quit|switch to|play|mute|unmute|volume)\b",
        ql,
    ))
    screen_triggers = [
        "what am i doing", "what i am doing", "what's on my screen", "what is on my screen",
        "see my screen", "look at my screen", "check my screen", "read my screen",
        "analyze my screen", "screen", "where is", "which app", "which window",
        "this error", "what is open", "what's open", "my desktop",
    ]
    if not is_file_or_app_cmd and any(p in ql for p in screen_triggers):
        from BACKEND.ScreenAwareness import analyze_live_screen
        owner_name = str(memory.get("nickname") or _get_env("Username", "Master"))
        state_manager.set_state("thinking", label="Looking at your screen...")
        ans = analyze_live_screen(q, owner_name, _get_env("GEMINI_API_KEY"), _get_env("GroqAPIKey"))
        return (clean_reply_text(ans), "speaking", None)

    # Mood / laugh checks
    if any(p in ql for p in ["laugh", "make me laugh", "joke", "funny", "haha", "hehe", "giggle"]):
        memory["mood"] = "happy"
        save_memory(memory)
        return ("Hahaha! Okay suno, aaj main pure desktop par ghoom-ghoom ke thak gayi, phir yaad aaya mere paas toh white sneakers hain!", "laughing", None)
    if any(p in ql for p in ["wave", "say hello", "say hi", "hello sumi", "hi sumi"]):
        return ("Hey! Hello! Main yahin hu aapke liye, bolo kya karu?", "greeting", None)
    if any(p in ql for p in ["i love you", "love you sumi", "miss you", "you are cute", "good girl"]):
        memory["mood"] = "happy"
        save_memory(memory)
        return ("Aww, thank you so much! Main hamesha aapke liye yahin hu.", "happy", None)

    # Battery / status check on Mac host (verified read-only tool)
    if any(p in ql for p in ["mac battery", "laptop battery", "battery status", "battery level", "computer status"]):
        ar = tool_registry.execute("battery_status", {}, user_request=q, intent="battery_status")
        if ar.verified:
            return (f"Aapke Mac ki battery abhi {ar.result.get('battery')} hai.", "idle", {"action_result": ar.to_dict()})
        return ("Sorry, main battery status read nahi kar payi.", "sad", {"action_result": ar.to_dict()})

    # File & Folder Management (verified filesystem execution + honest duplicate/failure reporting)
    mk_folder = re.search(
        r"(?:create|make|new)\s+(?:a\s+)?folder\s+(?:called|named)?\s*['\"]?([A-Za-z0-9 _.-]{1,60}?)['\"]?(?:\s+(?:on|in)\s+(?:my\s+|the\s+)?(desktop|documents|downloads))?[.!?]*$",
        q, flags=re.IGNORECASE,
    )
    if mk_folder:
        fname = mk_folder.group(1).strip()
        loc = (mk_folder.group(2) or "desktop").lower()
        ar = tool_registry.execute("create_folder", {"path": fname, "location": loc}, user_request=q, intent="create_folder")
        pet = personality_engine.next_pet_name()
        if ar.verified and ar.duplicate:
            return (f"That folder '{fname}' was already on your {loc}, {pet}, so I didn't create a duplicate.", "happy", {"action_result": ar.to_dict()})
        if ar.verified:
            return (f"Done, {pet}! Your '{fname}' folder is now created on your {loc} and verified.", "happy", {"action_result": ar.to_dict()})
        return (f"Sorry, {pet}. I couldn't create '{fname}' ({ar.error or 'failed'}).", "sad", {"action_result": ar.to_dict()})

    mk_file = re.search(
        r"(?:create|make|write)\s+(?:a\s+)?(?:text\s+)?file\s+(?:called|named)?\s*['\"]?([A-Za-z0-9 _.-]{1,60}?)['\"]?(?:\s+(?:on|in)\s+(?:my\s+|the\s+)?(desktop|documents|downloads))?\s+(?:with|containing|saying)\s+(.+)$",
        q, flags=re.IGNORECASE,
    )
    if mk_file:
        fname = mk_file.group(1).strip()
        loc = (mk_file.group(2) or "desktop").lower()
        content = mk_file.group(3).strip()
        ar = tool_registry.execute("create_file", {"path": fname, "location": loc, "content": content}, user_request=q, intent="create_file")
        pet = personality_engine.next_pet_name()
        if ar.verified and ar.duplicate:
            return (f"'{fname}' already exists on your {loc}, {pet}, so I didn't overwrite it.", "happy", {"action_result": ar.to_dict()})
        if ar.verified:
            return (f"Done, {pet}! I created '{fname}' on your {loc} and verified its contents.", "happy", {"action_result": ar.to_dict()})
        return (f"Sorry, {pet}. I couldn't create '{fname}' ({ar.error or 'failed'}).", "sad", {"action_result": ar.to_dict()})

    ren_match = re.search(
        r"rename\s+(?:the\s+|my\s+)?(?:file\s+|folder\s+)?['\"]?([A-Za-z0-9 _./-]+?)['\"]?\s+to\s+['\"]?([A-Za-z0-9 _.-]+?)['\"]?(?:\s+(?:on|in)\s+(?:my\s+|the\s+)?(desktop|documents|downloads))?[.!?]*$",
        q, flags=re.IGNORECASE,
    )
    if ren_match:
        src_name, new_name, loc = ren_match.group(1).strip(), ren_match.group(2).strip(), (ren_match.group(3) or "desktop").lower()
        ar = tool_registry.execute("rename_file", {"src": src_name, "new_name": new_name, "location": loc}, user_request=q, intent="rename_file")
        pet = personality_engine.next_pet_name()
        if ar.verified:
            return (f"Done, {pet}! Renamed '{src_name}' to '{new_name}' and verified it.", "happy", {"action_result": ar.to_dict()})
        return (f"Sorry, {pet}. I couldn't rename '{src_name}': {ar.message}", "sad", {"action_result": ar.to_dict()})

    find_file = re.search(r"(?:search files for|find (?:the )?file|locate file)\s+(.+?)[.!?]*$", q, flags=re.IGNORECASE)
    if find_file:
        fq = find_file.group(1).strip()
        ar = tool_registry.execute("search_files", {"query": fq}, user_request=q, intent="search_files")
        matches = ar.result.get("matches", [])
        pet = personality_engine.next_pet_name()
        if ar.verified and matches:
            names = ", ".join(os.path.basename(p) for p in matches[:5])
            return (f"I found {len(matches)} matching file(s), {pet}: {names}.", "speaking", {"action_result": ar.to_dict()})
        return (f"I checked your allowed folders, {pet}, and didn't find any file matching '{fq}'.", "thinking", {"action_result": ar.to_dict()})

    del_match = re.search(
        r"(?:delete|remove)\s+(?:the\s+|my\s+)?(?:file|folder)\s+['\"]?([A-Za-z0-9 _./-]+?)['\"]?(?:\s+(?:on|in)\s+(?:my\s+|the\s+)?(desktop|documents|downloads))?[.!?]*$",
        q, flags=re.IGNORECASE,
    )
    if del_match:
        tgt, loc = del_match.group(1).strip(), (del_match.group(2) or "desktop").lower()
        ar = tool_registry.execute("delete_file", {"path": tgt, "location": loc}, user_request=q, intent="delete_file", confirmed=False)
        pet = personality_engine.next_pet_name()
        return (f"Wait, {pet} — deleting '{tgt}' is destructive. Confirm first if you really want me to remove it (token: {ar.confirmation_token}).", "thinking", {"action_result": ar.to_dict()})

    # Unsupported external message sending (WhatsApp message / email) — NEVER pretend it was sent!
    msg_match = re.search(
        r"(?:send\s+(?:a\s+|an\s+)?(?:whatsapp|email|mail|text|msg|message)(?:\s+message)?\s+(?:to|for)\s+|"
        r"(?:message|msg|text|email)\s+.+\s+on\s+whatsapp|"
        r"whatsapp\s+(?:message|msg|kar(?:o| do)?)\s+)",
        ql,
    )
    if msg_match:
        channel = "email" if ("email" in ql or "mail" in ql) else "whatsapp"
        ar = tool_registry.execute("send_external_message", {"channel": channel, "recipient": "user_target", "message": q}, user_request=q, intent="send_external_message", confirmed=True)
        pet = personality_engine.next_pet_name()
        return (f"Sorry, {pet}. {ar.message}", "thinking", {"action_result": ar.to_dict()})

    # Natural verified Mac automation (English & Hinglish): open/close/switch/list apps, volume, YouTube, Google search
    if platform.system() == "Darwin":
        from BACKEND.Automation import GoogleSearch, PlayYoutube, YouTubeSearch

        # Running apps & switch app
        if re.search(r"\b(running apps|what apps are open|list open apps|which apps are running)\b", ql):
            ar = tool_registry.execute("list_running_apps", {}, user_request=q, intent="list_running_apps")
            if ar.verified:
                return (ar.message, "speaking", {"action_result": ar.to_dict()})
            return ("Sorry, main running apps ki list check nahi kar payi.", "sad", {"action_result": ar.to_dict()})

        sw_match = re.search(r"(?:switch to|bring up|focus)\s+(?:the\s+|app\s+)?([a-zA-Z0-9 .+-]{2,32})[.!?]*$", q, flags=re.IGNORECASE)
        if sw_match:
            ar = tool_registry.execute("switch_app", {"app": sw_match.group(1).strip()}, user_request=q, intent="switch_app")
            pet = personality_engine.next_pet_name()
            if ar.verified:
                return (f"Switched to {ar.result.get('app')}, {pet}!", "happy", {"action_result": ar.to_dict()})
            return (f"Sorry, {pet}, I couldn't switch to {sw_match.group(1).strip()}.", "sad", {"action_result": ar.to_dict()})

        # 1. Verified volume / mute controls
        vol_action = ""
        if re.search(r"\b(unmute|sound on|volume on)\b", ql):
            vol_action = "unmute"
        elif re.search(r"\b(mute|sound off|awaz band)\b", ql):
            vol_action = "mute"
        elif re.search(r"\b(volume up|increase volume|louder|awaz badhao|awaz tez)\b", ql):
            vol_action = "volume_up"
        elif re.search(r"\b(volume down|decrease volume|lower volume|quieter|awaz kam)\b", ql):
            vol_action = "volume_down"
        if vol_action:
            ar = tool_registry.execute("system_volume", {"action": vol_action}, user_request=q, intent="system_volume")
            pet = personality_engine.next_pet_name()
            if ar.verified:
                return (f"Done, {pet}! {ar.message}", "happy", {"action_result": ar.to_dict()})
            return (f"Sorry, {pet}, volume change verify nahi ho paya.", "sad", {"action_result": ar.to_dict()})

        # 2. Natural app open patterns (English + Hinglish) with OS-verified execution!
        open_target: Optional[str] = None
        open_patterns = [
            r"(?:can you |could you |please |pls |hey sumi[, ]+|sumi[, ]+)?(?:open|launch|start|run)\s+(?:up\s+)?(?:the\s+|my\s+|app\s+|on mac\s+)?([a-zA-Z0-9 .+-]{2,32}?)(?:\s+(?:app|application|for me|on mac|please|pls|right now|now|yaar|baby|honey))?[.!?]*$",
            r"^(?:can you |please |sumi[, ]+)?([a-zA-Z0-9 .+-]{2,28}?)\s+(?:khol(?:o| do| dena| de| sakti ho)?|open kar(?:o| do| dena| de)?)(?:\s+(?:na|please|pls|yaar))?[.!?]*$",
        ]
        for pat in open_patterns:
            m = re.search(pat, q, flags=re.IGNORECASE)
            if m:
                cand = m.group(1).strip(" .,!?")
                if cand.lower() not in {"it", "up", "file", "my heart", "the door", "up to me", "your eyes", "mind"}:
                    open_target = cand
                    break

        if open_target:
            ar = tool_registry.execute("open_app", {"app": open_target}, user_request=q, intent="open_app")
            pet = personality_engine.next_pet_name()
            app_disp = ar.result.get("app") or open_target
            if ar.status == "SUCCEEDED" and ar.verified:
                return (f"Done, {pet}! Maine {app_disp} open kar diya hai aur woh ab chal raha hai.", "happy", {"action_result": ar.to_dict()})
            if ar.status == "UNVERIFIED":
                return (f"I've sent the request to open {app_disp} in your browser, {pet}, though I couldn't verify the page finished loading yet.", "speaking", {"action_result": ar.to_dict()})
            return (f"Sorry, {pet}. I tried to open {app_disp}, but it didn't launch. Please check if it's installed.", "sad", {"action_result": ar.to_dict()})

        # 3. Natural app close patterns (English + Hinglish) with OS-verified exit!
        close_target: Optional[str] = None
        close_patterns = [
            r"(?:can you |could you |please |pls |sumi[, ]+)?(?:close|quit|exit|shut)\s+(?:the\s+|my\s+|app\s+)?([a-zA-Z0-9 .+-]{2,32}?)(?:\s+(?:app|for me|on mac|please|pls|now))?[.!?]*$",
            r"^(?:please |sumi[, ]+)?([a-zA-Z0-9 .+-]{2,28}?)\s+(?:band kar(?:o| do| dena| de)?|close kar(?:o| do)?)[.!?]*$",
        ]
        for pat in close_patterns:
            m = re.search(pat, q, flags=re.IGNORECASE)
            if m:
                cand = m.group(1).strip(" .,!?")
                if cand.lower() not in {"it", "this", "eyes", "door", "mouth", "listening"}:
                    close_target = cand
                    break

        if close_target:
            ar = tool_registry.execute("close_app", {"app": close_target}, user_request=q, intent="close_app")
            pet = personality_engine.next_pet_name()
            app_disp = ar.result.get("app") or close_target
            if ar.verified:
                return (f"Done, {pet}! Maine {app_disp} band kar diya hai.", "happy", {"action_result": ar.to_dict()})
            if ar.status == "UNVERIFIED":
                return (f"I asked {app_disp} to close, {pet}, though I couldn't verify it fully exited yet.", "thinking", {"action_result": ar.to_dict()})
            return (f"Sorry, {pet}, {app_disp} close nahi ho paya — shayad woh open nahi tha.", "thinking", {"action_result": ar.to_dict()})

        # 4. Play on YouTube (honestly reports browser request submitted)
        yt_play = re.search(r"(?:can you |please |sumi[, ]+)?play\s+(.+?)(?:\s+on\s+youtube)?[.!?]*$", q, flags=re.IGNORECASE)
        if yt_play and "game" not in ql:
            song = yt_play.group(1).strip()
            if song and len(song.split()) <= 10:
                if PlayYoutube(song):
                    return (f"I've sent the request to play {song} on YouTube, though I can't verify playback directly.", "speaking", None)
                if YouTubeSearch(song):
                    return (f"I opened a YouTube search request for {song}, though I can't verify the browser tab directly.", "speaking", None)
                return (f"Sorry, I couldn't open YouTube for {song}.", "sad", None)

        # 5. Google / YouTube search
        g_search = re.search(r"(?:search\s+(?:google\s+)?for|google)\s+(.+?)[.!?]*$", q, flags=re.IGNORECASE)
        if g_search:
            topic = g_search.group(1).strip()
            if topic:
                ar = tool_registry.execute("open_website", {"url": f"https://www.google.com/search?q={requests.utils.quote(topic)}"}, user_request=q, intent="google_search")
                return (f"I sent the Google search request for {topic}, though I can't verify the page finished loading yet.", "speaking", {"action_result": ar.to_dict()})

        yt_search = re.search(r"(?:search\s+youtube\s+for|youtube\s+(?:par|pe)\s+search)\s+(.+?)[.!?]*$", q, flags=re.IGNORECASE)
        if yt_search:
            topic = yt_search.group(1).strip()
            if topic:
                ar = tool_registry.execute("open_website", {"url": f"https://www.youtube.com/results?search_query={requests.utils.quote(topic)}"}, user_request=q, intent="youtube_search")
                return (f"I sent the YouTube search request for {topic}, though I can't verify the page finished loading yet.", "speaking", {"action_result": ar.to_dict()})

    return None


def _call_gemini(
    query: str,
    memory: dict,
    mode: Optional[PersonalityMode] = None,
    emotion_hint: str = "",
    allow_name_reveal: bool = False,
) -> Optional[str]:
    global _CACHED_GEMINI_MODEL
    api_key = _get_env("GEMINI_API_KEY")
    if not api_key:
        return None
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=api_key)
        history = memory.get("history", [])[-6:]
        turns: list[str] = []
        for entry in history:
            u = entry.get("user") or entry.get("query") or ""
            r = entry.get("response") or ""
            if u:
                turns.append(f"User: {u}")
            if r:
                turns.append(f"Sumi: {r}")
        convo = "\n".join(turns)
        prompt = f"{convo}\nUser: {query}\nSumi:" if convo else query

        candidates = [
            "gemini-3.5-flash-lite",
            "gemini-3.8-flash",
            "gemini-3.5-flash",
            "gemini-2.5-flash-lite",
        ]
        if _CACHED_GEMINI_MODEL:
            candidates = [_CACHED_GEMINI_MODEL] + [m for m in candidates if m != _CACHED_GEMINI_MODEL]

        sys_prompt = _build_system_prompt(memory, mode=mode, user_text=query, emotion_hint=emotion_hint, allow_name_reveal=allow_name_reveal)
        for model_name in candidates:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=sys_prompt,
                        temperature=0.80,
                        max_output_tokens=320,
                    ),
                )
                text = clean_reply_text(getattr(resp, "text", "") or "")
                if text:
                    _CACHED_GEMINI_MODEL = model_name
                    return text
            except Exception as inner_e:
                if _CACHED_GEMINI_MODEL == model_name:
                    _CACHED_GEMINI_MODEL = None
                print(f"[Sumi Gemini] {model_name} failed: {inner_e}")
                continue
    except Exception as e:
        print(f"[Sumi Gemini] Error: {e}")
    return None


def _call_groq(
    query: str,
    memory: dict,
    mode: Optional[PersonalityMode] = None,
    emotion_hint: str = "",
    allow_name_reveal: bool = False,
) -> Optional[str]:
    global _CACHED_GROQ_MODEL
    api_key = _get_env("GroqAPIKey")
    if not api_key:
        return None
    try:
        from groq import Groq  # type: ignore

        client = Groq(api_key=api_key)
        messages: list[Any] = [{"role": "system", "content": _build_system_prompt(memory, mode=mode, user_text=query, emotion_hint=emotion_hint, allow_name_reveal=allow_name_reveal)}]
        for entry in memory.get("history", [])[-6:]:
            u = entry.get("user") or entry.get("query") or ""
            r = entry.get("response") or ""
            if u:
                messages.append({"role": "user", "content": str(u)})
            if r:
                messages.append({"role": "assistant", "content": str(r)})
        messages.append({"role": "user", "content": query})

        # Working Groq model discovered from live log goes FIRST & is cached!
        candidates = [
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
            "meta-llama/llama-4-scout-17b-16e-instruct",
            "llama-3.3-70b-versatile",
        ]
        if _CACHED_GROQ_MODEL:
            candidates = [_CACHED_GROQ_MODEL] + [m for m in candidates if m != _CACHED_GROQ_MODEL]

        for model_name in candidates:
            try:
                completion = client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=0.7,
                    max_tokens=300,
                )
                raw = completion.choices[0].message.content or ""
                text = clean_reply_text(raw)
                if text:
                    _CACHED_GROQ_MODEL = model_name
                    return text
            except Exception as inner_e:
                if _CACHED_GROQ_MODEL == model_name:
                    _CACHED_GROQ_MODEL = None
                print(f"[Sumi Groq] {model_name} failed: {inner_e}")
                continue
    except Exception as e:
        print(f"[Sumi Groq] Error: {e}")
    return None


def process_message(user_text: str, source: str = "iphone") -> dict:
    """
    Process a user message or voice transcript.
    Returns dict: {reply, state, is_awake, mood, action, timestamp}
    """
    query = (user_text or "").strip()
    if not query:
        return {
            "reply": "",
            "state": state_manager.get_state(),
            "is_awake": state_manager.is_awake,
            "mood": state_manager.mood,
            "action": "none",
            "timestamp": time.time(),
        }

    memory = load_memory()
    current_state = state_manager.get_state()

    # Deduplicate rapid duplicate ASR events
    if conversation_sm.is_duplicate_turn(query):
        return {
            "reply": "",
            "state": state_manager.get_state(),
            "is_awake": state_manager.is_awake,
            "mood": state_manager.mood,
            "action": "duplicate",
            "timestamp": time.time(),
            **conversation_sm.snapshot(),
        }

    # Sleep command takes top priority
    if is_sleep_command(query):
        pet = personality_engine.next_pet_name()
        reply = f"Okay, {pet}, main so rahi hu. Jab bhi zaroorat ho, bas Hey Sumi bolna ya mujhe tap kar dena. Good night!"
        conversation_sm.mark_after_response(closing=True)
        conversation_manager.consume_pending_flow()
        state_manager.set_state("sleeping", label="Sleeping... Tap or say Hey Sumi", mood="calm")
        append_history(query, reply)
        return {
            "reply": reply,
            "state": "sleeping",
            "emotion": "sleepy",
            "voice_style": get_voice_style("sleepy"),
            "is_awake": False,
            "mood": "calm",
            "action": "sleep",
            "timestamp": time.time(),
            **conversation_sm.snapshot(),
        }

    # If currently sleeping, only wake on wake phrases
    if current_state == "sleeping" and not is_wake_command(query):
        return {
            "reply": "",
            "state": "sleeping",
            "is_awake": False,
            "mood": "calm",
            "action": "stay_asleep",
            "timestamp": time.time(),
        }

    # Wake command (only intercept when asleep or when it's a pure greeting/wake call)
    pure_wake_calls = {
        "wake", "wake up", "sumi", "hey sumi", "hi sumi", "hello sumi",
        "sumi wake", "utho", "uth jao", "are you awake", "come back",
        "good morning sumi", "good morning", "hey", "hi", "hello",
    }
    ql_clean = query.lower().strip(" .,!?")
    if current_state == "sleeping" or ql_clean in pure_wake_calls:
        greeting = get_greeting()
        state_manager.set_state("greeting", label=greeting, mood="happy")
        append_history(query, greeting)
        return {
            "reply": greeting,
            "state": "greeting",
            "is_awake": True,
            "mood": "happy",
            "action": "wake",
            "timestamp": time.time(),
        }

    # Active request — run full multi-turn conversation, emotion, departure/arrival & personality pipeline
    conversation_sm.begin_conversation_if_needed()
    conversation_sm.mark_processing()
    active_mode = personality_engine.detect_mode(query)
    emo = detect_emotion(query)
    emotion_name = emo["emotion"]
    allow_name_reveal = False
    expects_follow_up = False
    closing_turn = False
    topic = ""
    mentioned_place = ""
    extra: dict[str, Any] = {}

    state_manager.set_state("thinking", label=f"Hearing: {query}")

    # 0. Check multi-turn pending flows (reminder time, shopping item, destination, unfamiliar place info)
    pending = conversation_manager.peek_pending_flow()
    reply = ""
    next_state = ""

    if pending:
        ftype = pending["type"]
        fdata = pending.get("data", {})
        if ftype == "awaiting_reminder_time":
            due = extract_time_hint(query) or query.strip()
            task_txt = str(fdata.get("task") or "").strip()
            if conversation_manager.is_closing_turn(query):
                conversation_manager.consume_pending_flow()
                reply = f"No worries, {personality_engine.next_pet_name()}! I won't save that reminder."
                next_state = "idle"
                closing_turn = True
            else:
                conversation_manager.consume_pending_flow()
                add_reminder(task_txt, due=due)
                reply = f"All set, {personality_engine.next_pet_name()}! I've saved your reminder for {due}: {task_txt}."
                next_state = "happy"
                emotion_name = "happy"
                topic = "reminder"
        elif ftype == "awaiting_shopping_item":
            conversation_manager.consume_pending_flow()
            if conversation_manager.is_closing_turn(query):
                reply = f"Alright, {personality_engine.next_pet_name()}! Have a lovely time shopping and take care on the way."
                next_state = "greeting"
                closing_turn = True
            else:
                clean_item = re.sub(r"^(?:yes|yeah|haan|add|get|need|please)\s+", "", query, flags=re.IGNORECASE).strip(" .")
                add_shopping_item(clean_item or query)
                reply = f"Added {clean_item or query} to our shopping list! Drive safely and come back soon."
                next_state = "happy"
                emotion_name = "happy"
                topic = "shopping"
        elif ftype == "awaiting_destination":
            conversation_manager.consume_pending_flow()
            dep = handle_departure(f"I'm going to {query}", allow_online_places=True, google_key=_get_env("GOOGLE_MAPS_API_KEY"))
            if dep:
                reply = dep["reply"]
                next_state = dep["state"]
                emotion_name = dep["emotion"]
                expects_follow_up = bool(dep["expects_follow_up"])
                mentioned_place = dep.get("place", "")
                topic = "departure"
        elif ftype == "awaiting_place_info":
            conversation_manager.consume_pending_flow()
            pname = str(fdata.get("name") or "").strip()
            if pname and not conversation_manager.is_closing_turn(query):
                remember_place(pname, category="favorite", note=query.strip())
                reply = f"Oh, that sounds lovely! I'll remember {pname} from now on, {personality_engine.next_pet_name()}."
                next_state = "happy"
                emotion_name = "happy"
                mentioned_place = pname
                topic = "place_learned"
        elif ftype == "awaiting_day_update":
            conversation_manager.consume_pending_flow()
            if conversation_manager.is_closing_turn(query):
                reply = f"Hehe, one of those calm ordinary days, huh? I'm glad you're back — get comfortable, {personality_engine.next_pet_name()}."
                next_state = "sitting"
                emotion_name = "loving"
                closing_turn = True
            else:
                topic = "day_update"

    # 1. Dedicated Return Home / Arrival flow
    if not reply:
        arr = handle_arrival(query)
        if arr:
            reply = arr["reply"]
            next_state = arr["state"]
            emotion_name = arr["emotion"]
            expects_follow_up = bool(arr["expects_follow_up"])
            topic = "arrival"

    # 2. Dedicated Departure / Going Out + Place Intelligence flow
    if not reply:
        dep = handle_departure(query, allow_online_places=True, google_key=_get_env("GOOGLE_MAPS_API_KEY"))
        if dep:
            reply = dep["reply"]
            next_state = dep["state"]
            emotion_name = dep["emotion"]
            expects_follow_up = bool(dep["expects_follow_up"])
            mentioned_place = dep.get("place", "")
            topic = "departure"

    # 3. Instant local tools (time, reminders, shopping, screen vision, face recognition, move/chair)
    if not reply:
        tool_result = _handle_quick_tools(query, memory)
        if tool_result is not None:
            reply, next_state, meta = tool_result
            if meta is not None:
                allow_name_reveal = bool(meta.pop("allow_name_reveal", False))
                expects_follow_up = bool(meta.pop("expects_follow_up", False))
                extra.update(meta)

    # 4. Expressive Gemini/Groq companion brain guided by personality + emotion + memory + context
    if not reply:
        raw_reply = (
            _call_gemini(query, memory, mode=active_mode, emotion_hint=emo["prompt_hint"], allow_name_reveal=allow_name_reveal)
            or _call_groq(query, memory, mode=active_mode, emotion_hint=emo["prompt_hint"], allow_name_reveal=allow_name_reveal)
        )
        next_state = emo["expression"]
        if not raw_reply:
            pet = personality_engine.next_pet_name()
            reply = f"I'm right here listening, {pet}, though I couldn't connect online just now. Let's try again in a moment!"
            next_state = "sad"
            emotion_name = "sad"
        else:
            # Anti-hallucination guard: LLM may NEVER claim an action succeeded if no tool actually ran & verified!
            fake_done_pat = re.compile(
                r"\b(?:i(?:'ve| have)\s+(?:opened|closed|created|deleted|renamed|sent|moved|saved|completed|done)|"
                r"maine\s+.{0,35}?(?:khol diya|band kar diya|bhej diya|bana diya|delete kar diya|rename kar diya|save kar diya)|"
                r"(?:your\s+file|the\s+folder|the\s+message|the\s+email)\s+(?:has been|is now)\s+(?:created|sent|deleted|renamed|opened))\b",
                re.IGNORECASE,
            )
            if fake_done_pat.search(raw_reply):
                pet = personality_engine.next_pet_name()
                reply = f"Sorry, {pet}, I didn't actually run a verified tool for that action yet, so I won't claim it's done. Ask me clearly to do a supported task and I'll execute and verify it!"
                next_state = "thinking"
            else:
                reply = raw_reply

    conversation_sm.mark_responding()
    reply = personality_engine.polish_reply(reply, allow_name_reveal=allow_name_reveal)
    voice_style = get_voice_style(emotion_name)

    conversation_manager.record_turn(query, reply, topic=topic, emotion=emotion_name, place=mentioned_place)
    append_history(query, reply)
    conversation_sm.mark_after_response(expects_follow_up=expects_follow_up, closing=closing_turn)
    state_manager.set_state(next_state, label=reply, mood=emotion_name)
    return {
        "reply": reply,
        "state": next_state,
        "mode": active_mode,
        "emotion": emotion_name,
        "intensity": emo["intensity"],
        "voice_style": voice_style,
        "expects_follow_up": expects_follow_up,
        "is_awake": True,
        "mood": emotion_name,
        "action": "reply",
        "source": source,
        "timestamp": time.time(),
        **conversation_sm.snapshot(),
        **extra,
    }


def synthesize_tts_file(text: str, emotion: str = "casual") -> Optional[tuple[str, str]]:
    """
    Generate pronunciation-aware, cute young Hindi-accent female speech audio.
    Returns (file_path, mime_type) or None if unavailable (client falls back to device TTS).
    """
    cleaned = clean_reply_text(text)
    if not cleaned:
        return None

    from BACKEND.pronunciation_engine import prepare_text_for_speech

    spoken_text, lang_mode = prepare_text_for_speech(cleaned)
    if not spoken_text:
        return None

    vs = get_voice_style(emotion)
    provider = _get_env("SUMI_TTS_PROVIDER", "auto").lower()
    voice_id = _get_env("ELEVENLABS_VOICE_ID", "cgSgspJ2msm6clMCkdW9")
    digest = hashlib.sha1(f"v3-cute-hi:{provider}:{voice_id}:{lang_mode}:{emotion}:{spoken_text}".encode("utf-8")).hexdigest()[:16]
    mp3_path = os.path.join(TTS_CACHE_DIR, f"{digest}.mp3")
    m4a_path = os.path.join(TTS_CACHE_DIR, f"{digest}.m4a")

    if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 2048:
        return (mp3_path, "audio/mpeg")
    if os.path.exists(m4a_path) and os.path.getsize(m4a_path) > 2048:
        return (m4a_path, "audio/mp4")

    # 1. Primary Default (when ELEVENLABS_API_KEY is configured):
    #    ElevenLabs eleven_multilingual_v2 + Jessica ("cgSgspJ2msm6clMCkdW9" — Playful, Bright, Cute, Young)
    #    paired with Devanagari & phonetic pronunciation normalization for fluent Hindi/Hinglish!
    if provider in ("auto", "elevenlabs"):
        el_key = _get_env("ELEVENLABS_API_KEY")
        if el_key and len(el_key) > 20:
            try:
                url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
                resp = requests.post(
                    url,
                    headers={"xi-api-key": el_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
                    json={
                        "text": spoken_text,
                        "model_id": "eleven_multilingual_v2",
                        "voice_settings": {
                            "stability": vs["el_stability"],
                            "similarity_boost": 0.80,
                            "style": vs["el_style"],
                            "use_speaker_boost": True,
                        },
                    },
                    timeout=10,
                )
                if resp.status_code == 200 and len(resp.content) > 2048:
                    with open(mp3_path, "wb") as f:
                        f.write(resp.content)
                    return (mp3_path, "audio/mpeg")
                print(f"[Sumi TTS] ElevenLabs HTTP {resp.status_code}: {resp.text[:140]}")
            except Exception as e:
                print(f"[Sumi TTS] ElevenLabs skipped: {e}")

    # 2. Free Neural Fallback: edge-tts Indian female voices (hi-IN-SwaraNeural / en-IN-NeerjaExpressiveNeural)
    #    - Hindi / Hinglish -> hi-IN-SwaraNeural (native fluent Hindi accent, youthful cute pitch)
    #    - English          -> en-IN-NeerjaExpressiveNeural (consistent soft Indian female accent!)
    try:
        import asyncio
        import edge_tts  # type: ignore

        voice = "hi-IN-SwaraNeural" if lang_mode == "hindi" else "en-IN-NeerjaExpressiveNeural"

        async def _save():
            comm = edge_tts.Communicate(spoken_text, voice, pitch=vs["edge_pitch"], rate=vs["edge_rate"])
            await comm.save(mp3_path)

        asyncio.run(_save())
        if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 2048:
            return (mp3_path, "audio/mpeg")
    except ImportError:
        pass
    except Exception as e:
        print(f"[Sumi TTS] edge-tts failed: {e}")

    # 3. macOS built-in fallback (Lekha for Hindi/Hinglish, Veena/Rishi/Samantha for English)
    if platform.system() == "Darwin":
        aiff_path = os.path.join(TTS_CACHE_DIR, f"{digest}.aiff")
        voice = "Lekha" if lang_mode == "hindi" else "Samantha"
        try:
            subprocess.run(
                ["say", "-v", voice, "-r", str(vs["say_rate"]), "-o", aiff_path, spoken_text],
                capture_output=True,
                timeout=15,
                check=True,
            )
            subprocess.run(
                ["afconvert", "-f", "m4af", "-d", "aac", aiff_path, m4a_path],
                capture_output=True,
                timeout=15,
                check=True,
            )
            try:
                os.remove(aiff_path)
            except OSError:
                pass
            if os.path.exists(m4a_path) and os.path.getsize(m4a_path) > 2048:
                return (m4a_path, "audio/mp4")
            try:
                os.remove(m4a_path)
            except OSError:
                pass
        except Exception as e:
            print(f"[SUMI TTS] macOS say fallback failed: {e}")
            try:
                if os.path.exists(aiff_path):
                    os.remove(aiff_path)
            except OSError:
                pass

    return None
