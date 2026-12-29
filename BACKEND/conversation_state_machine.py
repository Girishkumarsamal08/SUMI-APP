# BACKEND/conversation_state_machine.py
"""
Phase 2 — Explicit One-By-One Conversation State Machine.

States:
  IDLE -> LISTENING -> PROCESSING -> RESPONDING -> WAITING_FOR_USER -> FOLLOW_UP -> COMPLETED -> IDLE

Prevents duplicate speech events, overlapping responses, and self-interruption loops.
"""

from __future__ import annotations

from enum import Enum
from threading import Lock
import time
import uuid
from typing import Optional


class ConvState(str, Enum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    PROCESSING = "PROCESSING"
    RESPONDING = "RESPONDING"
    WAITING_FOR_USER = "WAITING_FOR_USER"
    FOLLOW_UP = "FOLLOW_UP"
    COMPLETED = "COMPLETED"


class ConversationStateMachine:
    def __init__(self, dedupe_window_sec: float = 4.0) -> None:
        self._lock = Lock()
        self.state: ConvState = ConvState.IDLE
        self.conversation_id: str = str(uuid.uuid4())[:8]
        self.turn_count: int = 0
        self.last_user_text: str = ""
        self.last_user_ts: float = 0.0
        self.last_transition_ts: float = time.time()
        self.dedupe_window_sec: float = dedupe_window_sec

    def _set_locked(self, next_state: ConvState) -> None:
        self.state = next_state
        self.last_transition_ts = time.time()

    def begin_conversation_if_needed(self, max_idle_sec: float = 180.0) -> str:
        with self._lock:
            now = time.time()
            if self.state in {ConvState.IDLE, ConvState.COMPLETED} or (now - self.last_transition_ts > max_idle_sec):
                self.conversation_id = str(uuid.uuid4())[:8]
                self.turn_count = 0
            return self.conversation_id

    def is_duplicate_turn(self, user_text: str) -> bool:
        """Drop duplicate ASR transcripts fired back-to-back within dedupe_window_sec."""
        norm = " ".join((user_text or "").lower().split())
        if not norm:
            return True
        now = time.time()
        with self._lock:
            if norm == self.last_user_text and (now - self.last_user_ts) < self.dedupe_window_sec:
                return True
            self.last_user_text = norm
            self.last_user_ts = now
            return False

    def mark_listening(self) -> None:
        with self._lock:
            self._set_locked(ConvState.LISTENING)

    def mark_processing(self) -> int:
        with self._lock:
            if self.state in {ConvState.IDLE, ConvState.COMPLETED}:
                self.conversation_id = str(uuid.uuid4())[:8]
                self.turn_count = 0
            self.turn_count += 1
            self._set_locked(ConvState.PROCESSING)
            return self.turn_count

    def mark_responding(self) -> None:
        with self._lock:
            self._set_locked(ConvState.RESPONDING)

    def mark_after_response(self, *, expects_follow_up: bool = False, closing: bool = False) -> ConvState:
        with self._lock:
            if closing:
                self._set_locked(ConvState.COMPLETED)
            elif expects_follow_up:
                self._set_locked(ConvState.FOLLOW_UP)
            else:
                self._set_locked(ConvState.WAITING_FOR_USER)
            return self.state

    def mark_idle(self) -> None:
        with self._lock:
            self._set_locked(ConvState.IDLE)

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "conv_state": self.state.value,
                "conversation_id": self.conversation_id,
                "turn_count": self.turn_count,
                "last_transition_ts": self.last_transition_ts,
            }


conversation_sm = ConversationStateMachine()
