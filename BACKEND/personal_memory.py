# BACKEND/personal_memory.py
"""
Phase 5 — Structured 5-Layer Personal Memory for SUMI.

Stores persistent memory in Data/sumi_memory.json:
  1. owner                 : GIRISH KUMAR SAMAL (never spoken aloud!)
  2. long_term             : facts the user explicitly asked SUMI to remember
  3. preferences           : likes, dislikes, habits, favorite styles
  4. routines_and_projects : ongoing projects, study/work routines
  5. conversation_log      : summarized / recent conversation history
  (+ places are stored cleanly in BACKEND/location_intelligence.py -> Data/places_memory.json)
  (+ tasks/shopping in BACKEND/task_manager.py -> Data/reminders.json & Data/shopping_list.json)

Allows recalling, adding, correcting, and deleting any remembered item.
"""

from __future__ import annotations

import json
import os
from threading import Lock
import time
from typing import Any, Optional

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUMI_MEMORY_FILE = os.path.join(PROJECT_ROOT, "Data", "sumi_memory.json")

_lock = Lock()


def _default_schema() -> dict[str, Any]:
    return {
        "owner": {
            "full_name": "GIRISH KUMAR SAMAL",
            "never_use_real_name": True,
            "address_with": "cute pet names (honey, darling, love, sweetheart, jaan, cutie)",
        },
        "long_term": [],
        "preferences": {},
        "routines_and_projects": [],
        "updated_at": time.time(),
    }


def load_structured_memory() -> dict[str, Any]:
    with _lock:
        if not os.path.exists(SUMI_MEMORY_FILE):
            data = _default_schema()
            os.makedirs(os.path.dirname(SUMI_MEMORY_FILE), exist_ok=True)
            with open(SUMI_MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return data
        try:
            with open(SUMI_MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                base = _default_schema()
                base.update(data)
                base["owner"]["full_name"] = "GIRISH KUMAR SAMAL"
                base["owner"]["never_use_real_name"] = True
                return base
        except Exception:
            pass
        return _default_schema()


def save_structured_memory(data: dict[str, Any]) -> None:
    with _lock:
        data["updated_at"] = time.time()
        os.makedirs(os.path.dirname(SUMI_MEMORY_FILE), exist_ok=True)
        with open(SUMI_MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


def remember_fact(fact: str, category: str = "long_term") -> dict[str, Any]:
    clean = (fact or "").strip()
    if not clean:
        return {}
    data = load_structured_memory()
    target = "routines_and_projects" if category == "project" else "long_term"
    item = {"id": str(int(time.time() * 1000)), "text": clean, "created_at": time.time()}
    data[target].append(item)
    data[target] = data[target][-50:]
    save_structured_memory(data)
    return item


def delete_fact(fact_id: str) -> bool:
    data = load_structured_memory()
    changed = False
    for key in ("long_term", "routines_and_projects"):
        before = len(data.get(key, []))
        data[key] = [
            it for it in data.get(key, [])
            if not (isinstance(it, dict) and str(it.get("id")) == str(fact_id))
        ]
        if len(data[key]) != before:
            changed = True
    if changed:
        save_structured_memory(data)
    return changed


def set_preference(key: str, value: str) -> None:
    k = (key or "").strip().lower()
    if not k:
        return
    data = load_structured_memory()
    data["preferences"][k] = str(value).strip()
    save_structured_memory(data)


def format_memory_for_prompt() -> str:
    """Compact summary of persistent personal memory injected into SUMI's system prompt."""
    data = load_structured_memory()
    lines: list[str] = []
    def _item_text(it: Any) -> str:
        if isinstance(it, dict):
            return str(it.get("text") or "").strip()
        return str(it).strip()
    if data.get("long_term"):
        facts = "; ".join(t for t in (_item_text(it) for it in data["long_term"][-8:]) if t)
        if facts:
            lines.append(f"Things you remember about your master: {facts}")
    if data.get("routines_and_projects"):
        projs = "; ".join(t for t in (_item_text(it) for it in data["routines_and_projects"][-6:]) if t)
        if projs:
            lines.append(f"Ongoing projects/routines: {projs}")
    if data.get("preferences"):
        prefs = "; ".join(f"{k}={v}" for k, v in list(data["preferences"].items())[:8])
        lines.append(f"Preferences: {prefs}")
    try:
        from BACKEND.location_intelligence import list_places
        places = sorted(list_places(), key=lambda p: p.get("visits", 0), reverse=True)[:5]
        if places:
            p_str = ", ".join(f"{p['name']} ({p.get('category', 'place')})" for p in places)
            lines.append(f"Familiar places visited before: {p_str}")
    except Exception:
        pass
    return "\n".join(lines)
