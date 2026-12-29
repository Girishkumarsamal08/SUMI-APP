# BACKEND/conversation_manager.py
"""
Phase 2 — Multi-Turn Conversation & Context Manager.

Maintains short-term turn context, active dialogue topic/flow
(e.g. awaiting reminder time, departure destination, grocery item, unfamiliar place info),
and recognizes natural conversation closings without forcing endless follow-up questions.
"""

from __future__ import annotations

from collections import deque
from threading import Lock
import time
from typing import Any, Deque, Optional

from BACKEND.conversation_state_machine import conversation_sm


_CLOSING_PHRASES = (
    "no thanks", "no thank you", "that's all", "thats all", "nothing else",
    "i'm good", "im good", "already got everything", "all set", "got it thanks",
    "okay bye", "ok bye", "see you", "talk later", "ttyl", "catch you later",
)


class ConversationManager:
    def __init__(self, max_turns: int = 12) -> None:
        self._lock = Lock()
        self.turns: Deque[dict[str, Any]] = deque(maxlen=max_turns)
        self.pending_flow: Optional[dict[str, Any]] = None
        self.last_topic: str = ""
        self.last_place: str = ""

    def set_pending_flow(self, flow_type: str, data: Optional[dict[str, Any]] = None, ttl_sec: float = 120.0) -> None:
        with self._lock:
            self.pending_flow = {
                "type": flow_type,
                "data": data or {},
                "expires_at": time.time() + ttl_sec,
            }

    def peek_pending_flow(self) -> Optional[dict[str, Any]]:
        with self._lock:
            if not self.pending_flow:
                return None
            if time.time() > self.pending_flow["expires_at"]:
                self.pending_flow = None
                return None
            return dict(self.pending_flow)

    def consume_pending_flow(self) -> Optional[dict[str, Any]]:
        with self._lock:
            flow = self.pending_flow
            self.pending_flow = None
            if flow and time.time() > flow["expires_at"]:
                return None
            return flow

    def record_turn(self, user_text: str, reply_text: str, *, topic: str = "", emotion: str = "casual", place: str = "") -> None:
        with self._lock:
            self.turns.append({
                "ts": time.time(),
                "conversation_id": conversation_sm.conversation_id,
                "user": user_text,
                "sumi": reply_text,
                "topic": topic,
                "emotion": emotion,
            })
            if topic:
                self.last_topic = topic
            if place:
                self.last_place = place

    def is_closing_turn(self, user_text: str) -> bool:
        q = (user_text or "").lower().strip(" .,!?")
        if q in {"no", "nope", "nah", "nothing", "nothing much", "not much", "same old", "just normal", "bye", "ok", "okay", "done", "nahi", "kuch nahi", "kuch khas nahi"}:
            return True
        return any(p in q for p in _CLOSING_PHRASES)

    def recent_context_block(self, limit: int = 6) -> str:
        with self._lock:
            items = list(self.turns)[-limit:]
            topic = self.last_topic
            place = self.last_place
        if not items and not topic:
            return ""
        lines = []
        if topic:
            lines.append(f"Ongoing topic: {topic}")
        if place:
            lines.append(f"Recently mentioned place: {place}")
        for t in items:
            lines.append(f"User: {t['user']}")
            lines.append(f"Sumi: {t['sumi']}")
        return "\n".join(lines)

    def clear_short_term(self) -> None:
        with self._lock:
            self.turns.clear()
            self.pending_flow = None
            self.last_topic = ""
            self.last_place = ""


conversation_manager = ConversationManager()
