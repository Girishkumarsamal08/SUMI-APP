# BACKEND/task_manager.py
"""
Phase 6 — Personal Tasks, Shopping List & Respectful Proactive Companion Manager.

- Reminders with due time support & multi-turn confirmation
- Personal shopping / grocery list (Data/shopping_list.json)
- Quiet-hours-aware proactive nudges ONLY for genuine pending tasks
"""

from __future__ import annotations

import datetime
import json
import os
import re
from threading import Lock
import time
from typing import Any, Optional

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "Data")
REMINDERS_FILE = os.path.join(DATA_DIR, "reminders.json")
SHOPPING_FILE = os.path.join(DATA_DIR, "shopping_list.json")

_lock = Lock()


def _read_list(path: str) -> list[dict[str, Any]]:
    with _lock:
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []


def _write_list(path: str, items: list[dict[str, Any]]) -> None:
    with _lock:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(items, f, indent=2, ensure_ascii=False)


# ---- Shopping / Grocery List ----

def load_shopping_list() -> list[dict[str, Any]]:
    return _read_list(SHOPPING_FILE)


def add_shopping_item(item_text: str) -> dict[str, Any]:
    items = load_shopping_list()
    entry = {
        "id": str(int(time.time() * 1000)),
        "text": item_text.strip(),
        "done": False,
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    items.append(entry)
    _write_list(SHOPPING_FILE, items)
    return entry


def remove_shopping_item(item_id: str) -> bool:
    items = load_shopping_list()
    new_list = [i for i in items if str(i.get("id")) != str(item_id)]
    if len(new_list) != len(items):
        _write_list(SHOPPING_FILE, new_list)
        return True
    return False


def clear_shopping_list() -> None:
    _write_list(SHOPPING_FILE, [])


# ---- Time parsing for multi-turn reminders ----

def extract_time_hint(text: str) -> Optional[str]:
    """Extract a human-readable time/date phrase like '8 PM', '9:30 am', 'tomorrow morning'."""
    m = re.search(r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm)|tonight|tomorrow(?:\s+(?:morning|afternoon|evening|night))?|this\s+(?:evening|afternoon|morning)|in\s+\d+\s*(?:min|minute|minutes|hour|hours))\b", text or "", flags=re.IGNORECASE)
    return m.group(1).strip() if m else None


# ---- Respectful Proactive Check-ins (Quiet-Hours Aware) ----

def is_quiet_hours(start_hour: int = 23, end_hour: int = 7) -> bool:
    hour = datetime.datetime.now().hour
    if start_hour > end_hour:
        return hour >= start_hour or hour < end_hour
    return start_hour <= hour < end_hour


def get_proactive_nudge(reminders: list[dict[str, Any]]) -> Optional[str]:
    """Return a gentle reminder ONLY if there is a genuine pending task and outside quiet hours."""
    if is_quiet_hours():
        return None
    pending = [r for r in reminders if not r.get("done")]
    if not pending:
        return None
    first = pending[0]
    due = f" ({first['due']})" if first.get("due") else ""
    return f"You still have something pending from earlier: {first['text']}{due}. Want to knock it out today?"
