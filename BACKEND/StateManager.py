# BACKEND/StateManager.py

from threading import Lock
import time
from typing import Callable, Optional


STATE_ALIASES = {
    "sleep": "sleeping",
    "asleep": "sleeping",
    "wake": "waking",
    "greet": "greeting",
    "hello": "greeting",
    "talk": "speaking",
    "listen": "listening",
    "think": "thinking",
}


class StateManager:
    def __init__(self):
        self.lock = Lock()
        self.current_state = "idle"
        self.current_label = "Hi! I'm Sumi"
        self.mood = "happy"
        self.is_awake = True
        self.last_updated = time.time()
        self._listeners: list[Callable[[dict], None]] = []

        self.allowed_states = {
            "sleeping",
            "waking",
            "greeting",
            "idle",
            "walking",
            "sitting",
            "listening",
            "thinking",
            "speaking",
            "happy",
            "laughing",
            "sad",
            "error",
        }

    def subscribe(self, callback: Callable[[dict], None]) -> None:
        with self.lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[dict], None]) -> None:
        with self.lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    def normalize(self, state: str) -> Optional[str]:
        if not state:
            return None
        key = str(state).strip().lower()
        key = STATE_ALIASES.get(key, key)
        return key if key in self.allowed_states else None

    def _emit(self, snapshot: dict) -> None:
        with self.lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb(snapshot)
            except Exception as e:
                print(f"[MITO STATE] Listener error: {e}")

    def set_state(self, new_state: str, label: Optional[str] = None, mood: Optional[str] = None) -> bool:
        normalized = self.normalize(new_state)
        if normalized is None:
            print(f"[MITO STATE] Ignored invalid state: {new_state!r}")
            return False

        with self.lock:
            self.current_state = normalized
            if label is not None:
                self.current_label = str(label)
            if mood is not None:
                self.mood = str(mood)
            if normalized == "sleeping":
                self.is_awake = False
            elif normalized in {"waking", "greeting", "idle", "listening", "thinking", "speaking", "happy"}:
                self.is_awake = True
            self.last_updated = time.time()
            snapshot = self._snapshot_locked()

        print(f"[MITO STATE] -> {normalized}" + (f" | {label}" if label else ""))
        self._emit(snapshot)
        return True

    def set_label(self, label: str) -> None:
        with self.lock:
            self.current_label = str(label)
            self.last_updated = time.time()
            snapshot = self._snapshot_locked()
        self._emit(snapshot)

    def get_state(self) -> str:
        with self.lock:
            return self.current_state

    def get_snapshot(self) -> dict:
        with self.lock:
            return self._snapshot_locked()

    def _snapshot_locked(self) -> dict:
        return {
            "state": self.current_state,
            "label": self.current_label,
            "mood": self.mood,
            "is_awake": self.is_awake,
            "timestamp": self.last_updated,
        }


state_manager = StateManager()
