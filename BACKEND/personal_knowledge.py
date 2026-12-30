# BACKEND/personal_knowledge.py
"""
SUMI Personal Knowledge Architecture & Idempotent TXT Ingestion Engine.

Stores structured, persistent personal knowledge in Data/PersonalKnowledge/:
  - profile.json
  - education.json
  - projects.json
  - preferences.json
  - routines.json
  - places.json
  - goals.json
  - relationships.json
  - knowledge_index.json
  - ingestion_report.json

Key guarantees:
- Zero fabrication: preserves original meaning of every ingested fact.
- Idempotent TXT ingestion: tracks SHA-256 of ingested files so re-importing
  never creates duplicate facts.
- Duplicate & conflict detection: flags conflicting values for user review
  instead of silently overwriting.
- Selective context retrieval: retrieves ONLY facts relevant to the current
  conversation topic (never dumps the whole profile into every prompt).
- Full memory management: remember, update, forget, query, backup & restore.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import shutil
from threading import Lock
import time
from typing import Any, Optional

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PK_DIR = os.path.join(PROJECT_ROOT, "Data", "PersonalKnowledge")

CATEGORIES: tuple[str, ...] = (
    "profile",
    "education",
    "projects",
    "preferences",
    "routines",
    "places",
    "goals",
    "relationships",
    "other",
)

CATEGORY_FILES: dict[str, str] = {
    "profile": "profile.json",
    "education": "education.json",
    "projects": "projects.json",
    "preferences": "preferences.json",
    "routines": "routines.json",
    "places": "places.json",
    "goals": "goals.json",
    "relationships": "relationships.json",
    "other": "knowledge_index.json",
}

_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("education", ("college", "university", "school", "degree", "b.tech", "btech", "m.tech", "semester", "iter", "soa", "branch", "cse", "gpa", "cgpa", "study", "studying", "subject", "course", "exam", "academic", "class", "lab")),
    ("projects", ("project", "building", "built", "developing", "app", "website", "repo", "github", "sumi", "mito", "api", "backend", "frontend", "prototype", "firmware")),
    ("goals", ("goal", "dream", "aim", "career", "want to become", "plan to", "aspir", "future", "placement", "internship", "startup", "target")),
    ("routines", ("routine", "daily", "morning", "night", "sleep", "wake", "workout", "gym", "schedule", "every day", "habit", "evening")),
    ("places", ("live", "lives", "city", "hometown", "bhubaneswar", "odisha", "jagamara", "patia", "visit", "mall", "cafe", "airport", "station", "campus", "hostel", "address", "location")),
    ("relationships", ("friend", "mother", "father", "mom", "dad", "brother", "sister", "family", "girlfriend", "boyfriend", "partner", "roommate", "best friend", "colleague", "mentor")),
    ("preferences", ("like", "likes", "love", "loves", "prefer", "prefers", "favorite", "favourite", "hate", "dislike", "food", "music", "song", "movie", "color", "colour", "hobby", "hobbies", "interest", "call me", "nickname", "pet name", "language", "hindi", "hinglish", "english", "tone", "style")),
    ("profile", ("name", "full name", "born", "birthday", "dob", "age", "python", "swift", "java", "javascript", "typescript", "react", "next.js", "skill", "skills", "experience", "developer", "engineer", "student", "background", "bio")),
)

# Keywords used to detect factual conflicts (same attribute key, different value)
_CONFLICT_KEYS: tuple[str, ...] = (
    "college", "university", "name", "full name", "city", "hometown", "branch",
    "degree", "semester", "birthday", "age", "email", "phone", "favorite color",
    "favorite food", "preferred language", "nickname",
)


def _now_iso() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def _norm_text(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9\s]", " ", (text or "").lower()).split())


def _fact_id(category: str, fact_text: str) -> str:
    return hashlib.sha1(f"{category}:{_norm_text(fact_text)}".encode("utf-8")).hexdigest()[:12]


class PersonalKnowledgeStore:
    """Thread-safe persistent knowledge store with selective retrieval & TXT ingestion."""

    def __init__(self, base_dir: Optional[str] = None, *, seed_defaults: bool = True) -> None:
        self.base_dir = base_dir or DEFAULT_PK_DIR
        self._lock = Lock()
        os.makedirs(self.base_dir, exist_ok=True)
        self._ensure_files()
        if seed_defaults:
            self._seed_verified_defaults()

    def _path(self, filename: str) -> str:
        return os.path.join(self.base_dir, filename)

    def _read_json(self, filename: str, default: Any) -> Any:
        p = self._path(filename)
        if not os.path.exists(p):
            return default
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default

    def _write_json(self, filename: str, data: Any) -> None:
        os.makedirs(self.base_dir, exist_ok=True)
        tmp = self._path(filename + ".tmp")
        target = self._path(filename)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, target)

    def _ensure_files(self) -> None:
        with self._lock:
            for fname in ("profile.json", "education.json", "projects.json", "preferences.json",
                          "routines.json", "places.json", "goals.json", "relationships.json"):
                if not os.path.exists(self._path(fname)):
                    self._write_json(fname, {"facts": []})
            if not os.path.exists(self._path("knowledge_index.json")):
                self._write_json("knowledge_index.json", {
                    "ingested_sources": {},
                    "other_facts": [],
                    "conflicts": [],
                    "updated_at": _now_iso(),
                })
            if not os.path.exists(self._path("ingestion_report.json")):
                self._write_json("ingestion_report.json", {
                    "last_run": None,
                    "source_file": None,
                    "total_facts_extracted": 0,
                    "facts_stored": 0,
                    "duplicates_skipped": 0,
                    "categories_populated": [],
                    "conflicts": [],
                    "needs_confirmation": [],
                    "unprocessed_lines": [],
                    "status": "awaiting_user_txt",
                })

    def _seed_verified_defaults(self) -> None:
        """Seed ONLY explicitly confirmed facts from the user — never invent missing details."""
        defaults = [
            ("profile", "Master's full name is GIRISH KUMAR SAMAL (internal knowledge only — never address him by his real name).", "user_explicit", True, 1.0, "full name"),
            ("preferences", "Never address master by his real name; always use warm rotating pet names (honey, darling, love, sweetheart, jaan, cutie).", "user_explicit", True, 1.0, "preferred address"),
            ("education", "College is ITER (Siksha 'O' Anusandhan University), Bhubaneswar.", "user_explicit", True, 1.0, "college"),
            ("projects", "Developing SUMI, a living 3D personal AI companion for macOS and iPhone with web showcase.", "user_explicit", True, 1.0, "active project"),
        ]
        for cat, fact, src, confirmed, conf, key in defaults:
            self.add_fact(fact, category=cat, source=src, confirmed=confirmed, confidence=conf, attr_key=key, allow_duplicate=False)

    def _detect_category(self, text: str, current_heading: str = "") -> str:
        combined = f"{current_heading} {text}".lower()
        # Check explicit heading first if it maps cleanly
        if current_heading:
            hl = current_heading.lower()
            for cat, kws in _CATEGORY_KEYWORDS:
                if cat in hl or any(k in hl for k in kws[:3]):
                    return cat
        best_cat = "other"
        best_hits = 0
        for cat, kws in _CATEGORY_KEYWORDS:
            hits = sum(1 for k in kws if re.search(rf"\b{re.escape(k)}\b", combined))
            if hits > best_hits:
                best_hits = hits
                best_cat = cat
        return best_cat

    def _extract_attr_key(self, text: str) -> tuple[str, str]:
        """Extract simple (key, value) pair for conflict checking (e.g. 'College: ITER')."""
        m = re.match(r"^\s*([A-Za-z][A-Za-z /_-]{1,30})\s*[:=-]\s*(.+)$", text)
        if m:
            k = m.group(1).strip().lower()
            v = m.group(2).strip()
            return (k, v)
        ql = text.lower()
        for ck in _CONFLICT_KEYS:
            if re.search(rf"\b{re.escape(ck)}\s+(?:is|are|:)\s+(.+)", ql):
                val = re.split(rf"\b{re.escape(ck)}\s+(?:is|are|:)\s+", text, maxsplit=1, flags=re.IGNORECASE)[-1].strip(" .")
                return (ck, val)
        return ("", text.strip())

    def add_fact(
        self,
        fact: str,
        *,
        category: Optional[str] = None,
        source: str = "conversation",
        confirmed: bool = True,
        confidence: float = 0.95,
        attr_key: str = "",
        allow_duplicate: bool = False,
    ) -> dict[str, Any]:
        """Add a structured fact with duplicate and conflict detection."""
        clean = " ".join((fact or "").split()).strip()
        if not clean:
            return {"status": "empty", "fact": None}

        cat = category if category in CATEGORIES else self._detect_category(clean)
        detected_key, detected_val = self._extract_attr_key(clean)
        final_key = (attr_key or detected_key).strip().lower()
        now = _now_iso()
        fid = _fact_id(cat, clean)
        norm = _norm_text(clean)

        with self._lock:
            idx = self._read_json("knowledge_index.json", {"ingested_sources": {}, "other_facts": [], "conflicts": [], "updated_at": now})
            if cat == "other":
                facts: list[dict[str, Any]] = idx.setdefault("other_facts", [])
                target_file = "knowledge_index.json"
            else:
                target_file = CATEGORY_FILES[cat]
                store = self._read_json(target_file, {"facts": []})
                facts = store.setdefault("facts", [])

            # Duplicate check
            if not allow_duplicate:
                for existing in facts:
                    if existing.get("id") == fid or _norm_text(existing.get("fact", "")) == norm:
                        return {"status": "duplicate", "fact": existing, "category": cat}

            # Conflict check (same explicit attr_key with different value)
            conflict: Optional[dict[str, Any]] = None
            if final_key and final_key in _CONFLICT_KEYS:
                for existing in facts:
                    if (existing.get("attr_key") or "").lower() == final_key and _norm_text(existing.get("value", existing.get("fact", ""))) != _norm_text(detected_val):
                        conflict = {
                            "id": f"conf-{fid}",
                            "category": cat,
                            "attr_key": final_key,
                            "existing_fact": existing.get("fact"),
                            "new_fact": clean,
                            "source": source,
                            "detected_at": now,
                            "resolved": False,
                        }
                        idx.setdefault("conflicts", []).append(conflict)
                        break

            record = {
                "id": fid,
                "fact": clean,
                "category": cat,
                "attr_key": final_key,
                "value": detected_val,
                "source": source,
                "date_added": now,
                "last_updated": now,
                "confidence": round(float(confidence), 2),
                "confirmed": bool(confirmed),
                "needs_confirmation": conflict is not None or not confirmed,
            }
            facts.append(record)

            if cat == "other":
                idx["updated_at"] = now
                self._write_json("knowledge_index.json", idx)
            else:
                self._write_json(target_file, {"facts": facts})
                if conflict is not None:
                    idx["updated_at"] = now
                    self._write_json("knowledge_index.json", idx)

            return {
                "status": "conflict" if conflict else "stored",
                "fact": record,
                "conflict": conflict,
                "category": cat,
            }

    def update_fact(self, fact_id_or_query: str, new_fact: str) -> dict[str, Any]:
        """Update an existing fact by ID or substring match."""
        q = (fact_id_or_query or "").strip().lower()
        new_clean = " ".join((new_fact or "").split()).strip()
        if not q or not new_clean:
            return {"ok": False, "error": "Missing target or new fact text."}
        now = _now_iso()
        with self._lock:
            for cat in CATEGORIES:
                fname = CATEGORY_FILES[cat]
                if cat == "other":
                    data = self._read_json(fname, {"ingested_sources": {}, "other_facts": [], "conflicts": []})
                    facts = data.get("other_facts", [])
                else:
                    data = self._read_json(fname, {"facts": []})
                    facts = data.get("facts", [])
                for item in facts:
                    if item.get("id") == fact_id_or_query or q in item.get("fact", "").lower():
                        item["fact"] = new_clean
                        item["last_updated"] = now
                        item["confirmed"] = True
                        item["needs_confirmation"] = False
                        self._write_json(fname, data)
                        return {"ok": True, "updated": item, "category": cat}
        return {"ok": False, "error": "No matching remembered fact found."}

    def delete_fact(self, fact_id_or_query: str) -> dict[str, Any]:
        """Delete a remembered fact by ID or substring match."""
        q = (fact_id_or_query or "").strip().lower()
        if not q:
            return {"ok": False, "deleted": 0}
        deleted: list[dict[str, Any]] = []
        with self._lock:
            for cat in CATEGORIES:
                fname = CATEGORY_FILES[cat]
                if cat == "other":
                    data = self._read_json(fname, {"ingested_sources": {}, "other_facts": [], "conflicts": []})
                    facts = data.get("other_facts", [])
                    keep = []
                    for item in facts:
                        if item.get("id") == fact_id_or_query or q in item.get("fact", "").lower():
                            deleted.append(item)
                        else:
                            keep.append(item)
                    if len(keep) != len(facts):
                        data["other_facts"] = keep
                        data["updated_at"] = _now_iso()
                        self._write_json(fname, data)
                else:
                    data = self._read_json(fname, {"facts": []})
                    facts = data.get("facts", [])
                    keep = []
                    for item in facts:
                        if item.get("id") == fact_id_or_query or q in item.get("fact", "").lower():
                            deleted.append(item)
                        else:
                            keep.append(item)
                    if len(keep) != len(facts):
                        data["facts"] = keep
                        self._write_json(fname, data)
        return {"ok": len(deleted) > 0, "deleted": len(deleted), "items": deleted}

    def all_facts(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        with self._lock:
            for cat in CATEGORIES:
                fname = CATEGORY_FILES[cat]
                data = self._read_json(fname, {})
                items = data.get("other_facts", []) if cat == "other" else data.get("facts", [])
                if isinstance(items, list):
                    out.extend(items)
        return out

    def retrieve_relevant(self, query: str, max_items: int = 6) -> list[dict[str, Any]]:
        """
        Selective personal context retrieval — returns ONLY facts relevant to
        the current user query (never dumps the whole profile into every prompt!).
        """
        q = (query or "").lower().strip()
        if not q:
            return []
        q_tokens = set(re.findall(r"[a-z0-9]{2,}", q))
        active_cat = self._detect_category(q)
        scored: list[tuple[float, dict[str, Any]]] = []

        for item in self.all_facts():
            fact = str(item.get("fact", ""))
            fl = fact.lower()
            f_tokens = set(re.findall(r"[a-z0-9]{2,}", fl))
            overlap = len(q_tokens & f_tokens)
            score = overlap * 2.0
            if item.get("category") == active_cat and active_cat != "other":
                score += 1.5
            # Always lightly surface the address preference so tone stays consistent
            if item.get("attr_key") == "preferred address":
                score += 0.2
            if score >= 1.5:
                scored.append((score, item))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [it for _, it in scored[:max_items]]

    def format_relevant_context(self, query: str, max_items: int = 6) -> str:
        items = self.retrieve_relevant(query, max_items=max_items)
        if not items:
            return ""
        lines = [f"- [{it.get('category', 'other')}] {it.get('fact', '')}" for it in items]
        return "RELEVANT PERSONAL KNOWLEDGE (use naturally, never recite verbatim):\n" + "\n".join(lines)

    def summarize_known(self, topic: str = "") -> str:
        facts = self.retrieve_relevant(topic, max_items=8) if topic else self.all_facts()[:10]
        if not facts:
            return "I don't have any personal details saved about that yet."
        bullets = "; ".join(it["fact"] for it in facts if it.get("fact"))
        return bullets

    def ingest_txt_file(self, txt_path: str, *, force_reimport: bool = False) -> dict[str, Any]:
        """
        Idempotently ingest a complete personal TXT file into structured JSON categories.
        Tracks SHA-256 hash so re-running never creates duplicates.
        """
        abs_path = os.path.abspath(os.path.expanduser(txt_path))
        if not os.path.isfile(abs_path):
            return {"ok": False, "error": f"File not found: {abs_path}"}

        with open(abs_path, "rb") as f:
            raw_bytes = f.read()
        sha = hashlib.sha256(raw_bytes).hexdigest()
        text = raw_bytes.decode("utf-8", errors="replace")

        idx = self._read_json("knowledge_index.json", {"ingested_sources": {}, "other_facts": [], "conflicts": []})
        if not force_reimport and idx.get("ingested_sources", {}).get(abs_path) == sha:
            return {
                "ok": True,
                "status": "already_ingested",
                "source_file": abs_path,
                "sha256": sha,
                "message": "This exact TXT file was already imported; skipped to prevent duplicate facts.",
            }

        extracted = 0
        stored = 0
        duplicates = 0
        conflicts: list[dict[str, Any]] = []
        needs_confirm: list[str] = []
        unprocessed: list[str] = []
        cats_used: set[str] = set()
        current_heading = ""
        src_label = os.path.basename(abs_path)

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or set(line) <= {"-", "=", "_", "*", "#"}:
                continue
            # Section heading detection (e.g. "# Education", "## Projects", "EDUCATION:")
            if re.match(r"^#{1,4}\s+.+", line):
                current_heading = re.sub(r"^#{1,4}\s+", "", line).strip()
                continue
            if line.endswith(":") and len(line.split()) <= 5:
                current_heading = line[:-1].strip()
                continue

            # Strip list bullets cleanly
            clean = re.sub(r"^[-*•\d.)]+\s+", "", line).strip()
            if len(clean) < 3:
                unprocessed.append(line)
                continue

            extracted += 1
            cat = self._detect_category(clean, current_heading)
            # Mark speculative lines ("maybe", "might", "possibly") as unconfirmed
            inferred = bool(re.search(r"\b(maybe|might|probably|possibly|not sure|planning to maybe)\b", clean, re.IGNORECASE))
            res = self.add_fact(
                clean,
                category=cat,
                source=src_label,
                confirmed=not inferred,
                confidence=0.65 if inferred else 0.95,
            )
            st = res.get("status")
            if st == "stored":
                stored += 1
                cats_used.add(res.get("category", cat))
                if inferred:
                    needs_confirm.append(clean)
            elif st == "duplicate":
                duplicates += 1
            elif st == "conflict":
                stored += 1
                cats_used.add(res.get("category", cat))
                if res.get("conflict"):
                    conflicts.append(res["conflict"])
                needs_confirm.append(clean)
            else:
                unprocessed.append(line)

        # Record source hash
        idx = self._read_json("knowledge_index.json", {"ingested_sources": {}, "other_facts": [], "conflicts": []})
        idx.setdefault("ingested_sources", {})[abs_path] = sha
        idx["updated_at"] = _now_iso()
        self._write_json("knowledge_index.json", idx)

        report = {
            "last_run": _now_iso(),
            "source_file": abs_path,
            "sha256": sha,
            "total_facts_extracted": extracted,
            "facts_stored": stored,
            "duplicates_skipped": duplicates,
            "categories_populated": sorted(cats_used),
            "conflicts": conflicts,
            "needs_confirmation": needs_confirm,
            "unprocessed_lines": unprocessed,
            "status": "completed",
        }
        self._write_json("ingestion_report.json", report)
        return {"ok": True, **report}

    def get_report(self) -> dict[str, Any]:
        return self._read_json("ingestion_report.json", {"status": "awaiting_user_txt"})

    def backup(self, backup_dir: Optional[str] = None) -> str:
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = backup_dir or os.path.join(os.path.dirname(self.base_dir), f"PersonalKnowledge_backup_{stamp}")
        shutil.copytree(self.base_dir, dest, dirs_exist_ok=True)
        return dest

    def restore(self, backup_dir: str) -> bool:
        if not os.path.isdir(backup_dir):
            return False
        for name in os.listdir(backup_dir):
            src = os.path.join(backup_dir, name)
            if os.path.isfile(src) and name.endswith(".json"):
                shutil.copy2(src, self._path(name))
        return True


personal_knowledge = PersonalKnowledgeStore()
