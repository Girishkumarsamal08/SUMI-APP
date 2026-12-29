# BACKEND/location_intelligence.py
"""
Phase 3 — Location Awareness & Place Intelligence for SUMI.

- Recognizes real-world place categories (university/college, mall, market,
  airport, railway station, hospital, park, gym, cafe, restaurant, office, temple).
- Resolves known landmarks (e.g. ITER, Esplanade Mall) + personal saved places (Data/places_memory.json).
- Optionally queries Google Maps Places API (if GOOGLE_MAPS_API_KEY set) or OpenStreetMap Nominatim
  when online — never fabricates facts about unfamiliar places!
- Never tracks GPS silently without explicit user permission.
"""

from __future__ import annotations

import json
import os
import re
from threading import Lock
import time
from typing import Any, Optional

import requests

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLACES_MEMORY_FILE = os.path.join(PROJECT_ROOT, "Data", "places_memory.json")

_lock = Lock()

# Built-in regional & universal place knowledge (no fabricated details)
_KNOWN_PLACES: dict[str, dict[str, str]] = {
    "iter": {"name": "ITER, SOA University", "category": "college", "city": "Bhubaneswar"},
    "iter college": {"name": "ITER, SOA University", "category": "college", "city": "Bhubaneswar"},
    "iter university": {"name": "ITER, SOA University", "category": "college", "city": "Bhubaneswar"},
    "soa": {"name": "SOA University (ITER)", "category": "college", "city": "Bhubaneswar"},
    "soa university": {"name": "SOA University (ITER)", "category": "college", "city": "Bhubaneswar"},
    "siksha o anusandhan": {"name": "Siksha 'O' Anusandhan (ITER)", "category": "college", "city": "Bhubaneswar"},
    "jagamara": {"name": "Jagamara", "category": "neighbourhood", "city": "Bhubaneswar"},
    "esplanade": {"name": "Esplanade One Mall", "category": "mall", "city": "Bhubaneswar"},
    "esplanade mall": {"name": "Esplanade One Mall", "category": "mall", "city": "Bhubaneswar"},
    "esplanade one": {"name": "Esplanade One Mall", "category": "mall", "city": "Bhubaneswar"},
    "patia": {"name": "Patia", "category": "neighbourhood", "city": "Bhubaneswar"},
    "bhubaneswar airport": {"name": "Biju Patnaik International Airport", "category": "airport", "city": "Bhubaneswar"},
    "bhubaneswar station": {"name": "Bhubaneswar Railway Station", "category": "station", "city": "Bhubaneswar"},
    "kims": {"name": "KIMS Hospital", "category": "hospital", "city": "Bhubaneswar"},
    "aiims": {"name": "AIIMS", "category": "hospital", "city": ""},
}

_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("college", ("college", "university", "campus", "class", "classes", "iter", "soa", "iit", "nit", "school", "library", "lab", "hostel")),
    ("airport", ("airport", "flight", "terminal")),
    ("station", ("railway station", "train station", "station", "metro", "bus stand")),
    ("hospital", ("hospital", "clinic", "doctor", "checkup", "pharmacy", "medical")),
    ("mall", ("mall", "shopping mall", "plaza", "esplanade")),
    ("market", ("market", "bazaar", "bazar", "grocery", "groceries", "supermarket", "store", "shop", "shopping", "sabzi")),
    ("cafe", ("cafe", "coffee", "tea stall", "chai")),
    ("restaurant", ("restaurant", "dhaba", "dinner out", "lunch out", "eatery", "food court")),
    ("gym", ("gym", "workout", "fitness")),
    ("park", ("park", "garden", "lake", "ground")),
    ("temple", ("temple", "mandir", "church", "mosque")),
    ("office", ("office", "workplace", "studio", "work")),
    ("friends", ("friend's place", "friends place", "friend's house", "friends")),
    ("home", ("home", "house", "room", "flat")),
)


def _load_store() -> dict[str, Any]:
    with _lock:
        if not os.path.exists(PLACES_MEMORY_FILE):
            return {"location_permission": False, "places": {}}
        try:
            with open(PLACES_MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                data.setdefault("location_permission", False)
                data.setdefault("places", {})
                return data
        except Exception:
            pass
        return {"location_permission": False, "places": {}}


def _save_store(data: dict[str, Any]) -> None:
    with _lock:
        os.makedirs(os.path.dirname(PLACES_MEMORY_FILE), exist_ok=True)
        with open(PLACES_MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


def set_location_permission(allowed: bool) -> None:
    store = _load_store()
    store["location_permission"] = bool(allowed)
    _save_store(store)


def remember_place(name: str, category: str = "other", note: str = "", city: str = "") -> dict[str, Any]:
    key = name.strip().lower()
    if not key:
        return {}
    store = _load_store()
    existing = store["places"].get(key, {})
    record = {
        "name": name.strip(),
        "category": category or existing.get("category", "other"),
        "city": city or existing.get("city", ""),
        "note": note or existing.get("note", ""),
        "visits": int(existing.get("visits", 0)) + 1,
        "last_mentioned": time.time(),
    }
    store["places"][key] = record
    _save_store(store)
    return record


def list_places() -> list[dict[str, Any]]:
    return list(_load_store().get("places", {}).values())


def delete_place(name: str) -> bool:
    key = name.strip().lower()
    store = _load_store()
    if key in store["places"]:
        del store["places"][key]
        _save_store(store)
        return True
    return False


def infer_category(text: str) -> Optional[str]:
    q = (text or "").lower()
    for cat, kws in _CATEGORY_KEYWORDS:
        for kw in kws:
            if re.search(rf"\b{re.escape(kw)}\b", q):
                return cat
    return None


def extract_destination(text: str) -> Optional[str]:
    """Extract a destination name from phrases like 'I'm going to ITER today'."""
    q = (text or "").strip()
    patterns = [
        r"(?:i(?:'m| am)|gonna|will be|heading|leaving|going)\s+(?:to|towards|over to|for|at)\s+(?:the\s+|my\s+)?([A-Za-z0-9][A-Za-z0-9 '&-]{1,40})",
        r"(?:visit|visiting|off to|headed to)\s+(?:the\s+|my\s+)?([A-Za-z0-9][A-Za-z0-9 '&-]{1,40})",
    ]
    for pat in patterns:
        m = re.search(pat, q, flags=re.IGNORECASE)
        if m:
            raw = m.group(1).strip()
            # Trim trailing filler words ("today", "now", "soon", "for ...")
            raw = re.split(r"\b(?:today|now|tonight|tomorrow|soon|later|right now|sumi|for|to buy|to get|to meet|with|in|at|by|after)\b", raw, maxsplit=1, flags=re.IGNORECASE)[0]
            raw = raw.strip(" .,!?")
            if raw and raw.lower() not in {"out", "outside", "sleep", "bed", "rest", "nap", "left", "right", "center", "top", "bottom", "dock"}:
                return raw
    return None


def _lookup_online_place(place_name: str, google_key: str = "") -> Optional[dict[str, str]]:
    """Optional online lookup via Google Places or OpenStreetMap Nominatim (no fabrication)."""
    if google_key:
        try:
            r = requests.get(
                "https://maps.googleapis.com/maps/api/place/findplacefromtext/json",
                params={"input": place_name, "inputtype": "textquery", "fields": "name,types,formatted_address", "key": google_key},
                timeout=3.5,
            )
            if r.status_code == 200:
                cands = r.json().get("candidates", [])
                if cands:
                    c = cands[0]
                    types = " ".join(c.get("types", []))
                    cat = infer_category(types) or "place"
                    return {"name": c.get("name", place_name), "category": cat, "address": c.get("formatted_address", "")}
        except Exception:
            pass
    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": place_name, "format": "json", "limit": 1},
            headers={"User-Agent": "SumiPersonalCompanion/2.0"},
            timeout=3.0,
        )
        if r.status_code == 200:
            items = r.json()
            if items:
                it = items[0]
                disp = it.get("display_name", "")
                cat = infer_category(f"{it.get('type', '')} {it.get('class', '')} {disp}") or "place"
                return {"name": place_name, "category": cat, "address": disp}
    except Exception:
        pass
    return None


def resolve_place(place_name: str, *, allow_online: bool = False, google_key: str = "") -> dict[str, Any]:
    """
    Resolve a place cleanly without ever inventing details:
    Returns {name, category, familiar, known, visits, note, city}.
    """
    clean = (place_name or "").strip()
    key = clean.lower()
    store = _load_store()

    # 1. Personal memory first
    if key in store["places"]:
        rec = store["places"][key]
        return {
            "name": rec["name"],
            "category": rec.get("category", "other"),
            "city": rec.get("city", ""),
            "note": rec.get("note", ""),
            "visits": int(rec.get("visits", 0)),
            "familiar": True,
            "known": True,
        }

    # 2. Built-in known landmarks
    if key in _KNOWN_PLACES:
        kp = _KNOWN_PLACES[key]
        return {
            "name": kp["name"],
            "category": kp["category"],
            "city": kp.get("city", ""),
            "note": "",
            "visits": 0,
            "familiar": False,
            "known": True,
        }

    # 3. Category keyword recognition (e.g. "the market", "college", "hospital")
    cat = infer_category(clean)
    if cat:
        return {
            "name": clean,
            "category": cat,
            "city": "",
            "note": "",
            "visits": 0,
            "familiar": False,
            "known": True,
        }

    # 4. Optional online lookup
    if allow_online:
        found = _lookup_online_place(clean, google_key=google_key)
        if found:
            return {
                "name": found["name"],
                "category": found["category"],
                "city": found.get("address", ""),
                "note": "",
                "visits": 0,
                "familiar": False,
                "known": True,
            }

    # 5. Unfamiliar place — be honest! Never invent details.
    return {
        "name": clean,
        "category": "unknown",
        "city": "",
        "note": "",
        "visits": 0,
        "familiar": False,
        "known": False,
    }
