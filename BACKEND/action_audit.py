# BACKEND/action_audit.py
"""
Persistent Automation Execution Audit Log & Result Schema for SUMI.

Writes JSONL records to Data/Automation/:
  - execution_history.jsonl   (every action attempt)
  - failed_actions.jsonl      (FAILED / UNVERIFIED / PARTIALLY_COMPLETED)
  - pending_actions.jsonl     (AWAITING_CONFIRMATION / PENDING)

Status enum (never mark pending or unverified actions as SUCCEEDED):
  PENDING | RUNNING | SUCCEEDED | FAILED | PARTIALLY_COMPLETED |
  AWAITING_CONFIRMATION | UNVERIFIED | CANCELLED
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import datetime
import json
import os
from threading import Lock
import time
from typing import Any, Optional
import uuid

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_AUDIT_DIR = os.path.join(PROJECT_ROOT, "Data", "Automation")

STATUS_PENDING = "PENDING"
STATUS_RUNNING = "RUNNING"
STATUS_SUCCEEDED = "SUCCEEDED"
STATUS_FAILED = "FAILED"
STATUS_PARTIAL = "PARTIALLY_COMPLETED"
STATUS_AWAITING_CONFIRM = "AWAITING_CONFIRMATION"
STATUS_UNVERIFIED = "UNVERIFIED"
STATUS_CANCELLED = "CANCELLED"


def _now_iso() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


@dataclass
class ActionResult:
    action_id: str
    request: str
    intent: str
    tool: str
    status: str
    verified: bool
    message: str
    started_at: str
    completed_at: str
    result: dict[str, Any] = field(default_factory=dict)
    verification: dict[str, Any] = field(default_factory=dict)
    error: str = ""
    safety_tier: str = "REVERSIBLE"
    duplicate: bool = False
    confirmation_token: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def make_action_id() -> str:
    return f"act-{int(time.time())}-{uuid.uuid4().hex[:6]}"


class ActionAuditLogger:
    def __init__(self, audit_dir: Optional[str] = None) -> None:
        self.audit_dir = audit_dir or DEFAULT_AUDIT_DIR
        self._lock = Lock()
        os.makedirs(self.audit_dir, exist_ok=True)

    def _append_jsonl(self, filename: str, record: dict[str, Any]) -> None:
        path = os.path.join(self.audit_dir, filename)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def log(self, action: ActionResult) -> None:
        payload = action.to_dict()
        with self._lock:
            os.makedirs(self.audit_dir, exist_ok=True)
            self._append_jsonl("execution_history.jsonl", payload)
            if action.status in {STATUS_FAILED, STATUS_UNVERIFIED, STATUS_PARTIAL}:
                self._append_jsonl("failed_actions.jsonl", payload)
            if action.status in {STATUS_PENDING, STATUS_AWAITING_CONFIRM}:
                self._append_jsonl("pending_actions.jsonl", payload)

    def recent(self, limit: int = 20, filename: str = "execution_history.jsonl") -> list[dict[str, Any]]:
        path = os.path.join(self.audit_dir, filename)
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                lines = [ln.strip() for ln in f if ln.strip()]
            out = []
            for ln in lines[-limit:]:
                try:
                    out.append(json.loads(ln))
                except Exception:
                    continue
            return out
        except Exception:
            return []


audit_logger = ActionAuditLogger()
