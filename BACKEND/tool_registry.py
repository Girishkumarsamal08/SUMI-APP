# BACKEND/tool_registry.py
"""
Central Allowlisted Tool Registry + Execution + Mandatory Post-Execution Verification.

Safety tiers:
  - READ_ONLY            : safe read/inspect calls (battery, system info, read file, list folder, reminders)
  - REVERSIBLE           : create folder/file, rename, open/close/switch app, reminder, note, volume
  - EXTERNAL_SIDE_EFFECT : sending messages/emails, external API writes (requires confirmation + real auth)
  - DESTRUCTIVE          : deleting files/folders (requires explicit confirmation)

Golden Rule:
  "Never say something is done unless it has actually been executed AND verified."
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass
import datetime
import json
import os
import platform
import re
import shutil
import subprocess
from threading import Lock
import time
from typing import Any, Callable, Optional
import uuid
import webbrowser

from BACKEND.action_audit import (
    STATUS_AWAITING_CONFIRM,
    STATUS_FAILED,
    STATUS_PARTIAL,
    STATUS_SUCCEEDED,
    STATUS_UNVERIFIED,
    ActionAuditLogger,
    ActionResult,
    audit_logger as default_audit_logger,
    make_action_id,
)

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME_DIR = os.path.expanduser("~")
DEFAULT_REMINDERS_FILE = os.path.join(PROJECT_ROOT, "Data", "reminders.json")
DEFAULT_NOTES_DIR = os.path.join(PROJECT_ROOT, "Data", "notes")


def _now_iso() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


@dataclass
class ToolSpec:
    name: str
    description: str
    required_params: tuple[str, ...]
    safety_tier: str
    timeout_sec: float
    execute_fn: Callable[[dict[str, Any]], dict[str, Any]]
    verify_fn: Callable[[dict[str, Any], dict[str, Any]], tuple[bool, dict[str, Any]]]


class ToolRegistry:
    """Allowlisted, verified tool execution engine with confirmation queue & audit logging."""

    def __init__(
        self,
        *,
        allowed_roots: Optional[list[str]] = None,
        reminders_file: Optional[str] = None,
        notes_dir: Optional[str] = None,
        audit: Optional[ActionAuditLogger] = None,
    ) -> None:
        self.allowed_roots = [os.path.realpath(p) for p in (allowed_roots or [
            os.path.join(HOME_DIR, "Desktop"),
            os.path.join(HOME_DIR, "Documents"),
            os.path.join(HOME_DIR, "Downloads"),
            os.path.join(PROJECT_ROOT, "Data"),
        ])]
        self.reminders_file = reminders_file or DEFAULT_REMINDERS_FILE
        self.notes_dir = notes_dir or DEFAULT_NOTES_DIR
        self.audit = audit or default_audit_logger
        self._lock = Lock()
        self._pending_confirmations: dict[str, dict[str, Any]] = {}
        self.tools: dict[str, ToolSpec] = {}
        self._register_builtin_tools()

    # ---------- Path & Safety Helpers ----------

    def resolve_user_path(self, raw_path: str, base_hint: str = "") -> str:
        """Resolve friendly aliases ('desktop', 'documents', 'downloads') to absolute paths."""
        hint = (base_hint or "").strip().lower()
        name = (raw_path or "").strip()
        if hint in ("desktop", "on desktop", "my desktop"):
            return os.path.realpath(os.path.join(HOME_DIR, "Desktop", name))
        if hint in ("documents", "my documents"):
            return os.path.realpath(os.path.join(HOME_DIR, "Documents", name))
        if hint in ("downloads", "my downloads"):
            return os.path.realpath(os.path.join(HOME_DIR, "Downloads", name))
        expanded = os.path.expanduser(name)
        if not os.path.isabs(expanded):
            expanded = os.path.join(HOME_DIR, "Desktop", expanded)
        return os.path.realpath(expanded)

    def is_path_allowed(self, target_path: str) -> bool:
        real = os.path.realpath(target_path)
        for root in self.allowed_roots:
            if real == root or real.startswith(root + os.sep):
                return True
        return False

    def register(self, spec: ToolSpec) -> None:
        self.tools[spec.name] = spec

    # ---------- Core Execution Pipeline ----------

    def execute(
        self,
        tool_name: str,
        params: dict[str, Any],
        *,
        user_request: str = "",
        intent: str = "",
        confirmed: bool = False,
    ) -> ActionResult:
        started = _now_iso()
        aid = make_action_id()

        if tool_name not in self.tools:
            res = ActionResult(
                action_id=aid,
                request=user_request,
                intent=intent or tool_name,
                tool=tool_name,
                status=STATUS_FAILED,
                verified=False,
                message=f"Unsupported action: tool '{tool_name}' is not in SUMI's allowlisted registry.",
                started_at=started,
                completed_at=_now_iso(),
                error="unsupported_tool",
            )
            self.audit.log(res)
            return res

        spec = self.tools[tool_name]
        missing = [p for p in spec.required_params if params.get(p) in (None, "")]
        if missing:
            res = ActionResult(
                action_id=aid,
                request=user_request,
                intent=intent or tool_name,
                tool=tool_name,
                status=STATUS_FAILED,
                verified=False,
                message=f"Missing required info for {tool_name}: {', '.join(missing)}.",
                started_at=started,
                completed_at=_now_iso(),
                error=f"missing_params:{','.join(missing)}",
                safety_tier=spec.safety_tier,
            )
            self.audit.log(res)
            return res

        # Confirmation gate for destructive / external side effects
        if spec.safety_tier in ("DESTRUCTIVE", "EXTERNAL_SIDE_EFFECT") and not confirmed:
            token = f"cfm-{uuid.uuid4().hex[:8]}"
            with self._lock:
                self._pending_confirmations[token] = {
                    "tool": tool_name,
                    "params": dict(params),
                    "user_request": user_request,
                    "intent": intent or tool_name,
                    "created_at": time.time(),
                }
            res = ActionResult(
                action_id=aid,
                request=user_request,
                intent=intent or tool_name,
                tool=tool_name,
                status=STATUS_AWAITING_CONFIRM,
                verified=False,
                message=f"Please confirm before I run {tool_name} ({spec.safety_tier}).",
                started_at=started,
                completed_at=_now_iso(),
                safety_tier=spec.safety_tier,
                confirmation_token=token,
            )
            self.audit.log(res)
            return res

        # Actual execution inside bounded timeout
        exec_out: dict[str, Any] = {}
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(spec.execute_fn, dict(params))
                exec_out = future.result(timeout=spec.timeout_sec)
        except FuturesTimeoutError:
            res = ActionResult(
                action_id=aid,
                request=user_request,
                intent=intent or tool_name,
                tool=tool_name,
                status=STATUS_FAILED,
                verified=False,
                message="The operation timed out, so I can't confirm it completed.",
                started_at=started,
                completed_at=_now_iso(),
                error=f"timeout_after_{spec.timeout_sec}s",
                safety_tier=spec.safety_tier,
            )
            self.audit.log(res)
            return res
        except PermissionError as e:
            res = ActionResult(
                action_id=aid,
                request=user_request,
                intent=intent or tool_name,
                tool=tool_name,
                status=STATUS_FAILED,
                verified=False,
                message="Permission was denied, so the action wasn't completed.",
                started_at=started,
                completed_at=_now_iso(),
                error=f"permission_denied:{e}",
                safety_tier=spec.safety_tier,
            )
            self.audit.log(res)
            return res
        except Exception as e:
            res = ActionResult(
                action_id=aid,
                request=user_request,
                intent=intent or tool_name,
                tool=tool_name,
                status=STATUS_FAILED,
                verified=False,
                message=f"I tried, but something went wrong ({type(e).__name__}).",
                started_at=started,
                completed_at=_now_iso(),
                error=str(e),
                safety_tier=spec.safety_tier,
            )
            self.audit.log(res)
            return res

        # Honor explicit failure/unsupported/duplicate flags returned by execute_fn
        if exec_out.get("ok") is False:
            res = ActionResult(
                action_id=aid,
                request=user_request,
                intent=intent or tool_name,
                tool=tool_name,
                status=exec_out.get("status", STATUS_FAILED),
                verified=False,
                message=str(exec_out.get("message") or "The operation failed."),
                started_at=started,
                completed_at=_now_iso(),
                result=exec_out,
                error=str(exec_out.get("error") or "execution_failed"),
                safety_tier=spec.safety_tier,
            )
            self.audit.log(res)
            return res

        # Mandatory post-execution verification!
        try:
            verified, v_detail = spec.verify_fn(params, exec_out)
        except Exception as ve:
            verified, v_detail = False, {"verify_error": str(ve)}

        status = exec_out.get("status")
        if not status:
            status = STATUS_SUCCEEDED if verified else STATUS_UNVERIFIED

        res = ActionResult(
            action_id=aid,
            request=user_request,
            intent=intent or tool_name,
            tool=tool_name,
            status=status,
            verified=bool(verified),
            message=str(exec_out.get("message") or ("Completed and verified." if verified else "Submitted, but could not verify the final result.")),
            started_at=started,
            completed_at=_now_iso(),
            result=exec_out,
            verification=v_detail,
            safety_tier=spec.safety_tier,
            duplicate=bool(exec_out.get("duplicate", False)),
        )
        self.audit.log(res)
        return res

    def execute_multi_step(self, steps: list[tuple[str, dict[str, Any]]], *, user_request: str = "") -> dict[str, Any]:
        """Run a multi-step plan and report PARTIALLY_COMPLETED accurately if only some steps succeed."""
        results: list[ActionResult] = []
        succeeded = 0
        failed = 0
        for tool_name, params in steps:
            r = self.execute(tool_name, params, user_request=user_request)
            results.append(r)
            if r.status == STATUS_SUCCEEDED and r.verified:
                succeeded += 1
            else:
                failed += 1
        if succeeded == len(steps):
            overall = STATUS_SUCCEEDED
        elif succeeded > 0 and failed > 0:
            overall = STATUS_PARTIAL
        else:
            overall = STATUS_FAILED
        return {
            "status": overall,
            "succeeded": succeeded,
            "failed": failed,
            "total": len(steps),
            "steps": [r.to_dict() for r in results],
        }

    def confirm(self, token: str) -> ActionResult:
        with self._lock:
            pending = self._pending_confirmations.pop(token, None)
        if not pending:
            return ActionResult(
                action_id=make_action_id(),
                request="",
                intent="confirm",
                tool="confirm",
                status=STATUS_FAILED,
                verified=False,
                message="That confirmation request expired or wasn't found.",
                started_at=_now_iso(),
                completed_at=_now_iso(),
                error="invalid_token",
            )
        return self.execute(
            pending["tool"],
            pending["params"],
            user_request=pending["user_request"],
            intent=pending["intent"],
            confirmed=True,
        )

    # ---------- Built-In Real Verified Tools ----------

    def _register_builtin_tools(self) -> None:
        # 1. File & Folder Management
        self.register(ToolSpec(
            name="create_folder",
            description="Create a folder inside allowed user directories (Desktop, Documents, Downloads, Data).",
            required_params=("path",),
            safety_tier="REVERSIBLE",
            timeout_sec=5.0,
            execute_fn=self._exec_create_folder,
            verify_fn=lambda _p, out: (
                bool(out.get("path")) and os.path.isdir(out["path"]),
                {"exists": bool(out.get("path")) and os.path.isdir(out["path"]), "path": out.get("path")},
            ),
        ))

        self.register(ToolSpec(
            name="create_file",
            description="Create a text file with content inside allowed directories and verify its contents.",
            required_params=("path", "content"),
            safety_tier="REVERSIBLE",
            timeout_sec=5.0,
            execute_fn=self._exec_create_file,
            verify_fn=self._verify_file_content,
        ))

        self.register(ToolSpec(
            name="read_file",
            description="Read a text file from allowed directories.",
            required_params=("path",),
            safety_tier="READ_ONLY",
            timeout_sec=5.0,
            execute_fn=self._exec_read_file,
            verify_fn=lambda _p, out: (out.get("ok") is True and "content" in out, {"bytes": out.get("bytes", 0)}),
        ))

        self.register(ToolSpec(
            name="rename_file",
            description="Rename a file or folder inside allowed directories and verify the new path.",
            required_params=("src", "new_name"),
            safety_tier="REVERSIBLE",
            timeout_sec=5.0,
            execute_fn=self._exec_rename_file,
            verify_fn=lambda _p, out: (
                bool(out.get("dst")) and os.path.exists(out["dst"]) and not os.path.exists(out.get("src", "")),
                {"dst_exists": bool(out.get("dst")) and os.path.exists(out["dst"]), "src_gone": not os.path.exists(out.get("src", ""))},
            ),
        ))

        self.register(ToolSpec(
            name="search_files",
            description="Search for files matching a query inside allowed directories.",
            required_params=("query",),
            safety_tier="READ_ONLY",
            timeout_sec=8.0,
            execute_fn=self._exec_search_files,
            verify_fn=lambda _p, out: (isinstance(out.get("matches"), list), {"count": len(out.get("matches", []))}),
        ))

        self.register(ToolSpec(
            name="delete_file",
            description="Delete a file (DESTRUCTIVE — always requires explicit user confirmation).",
            required_params=("path",),
            safety_tier="DESTRUCTIVE",
            timeout_sec=5.0,
            execute_fn=self._exec_delete_file,
            verify_fn=lambda _p, out: (bool(out.get("path")) and not os.path.exists(out["path"]), {"removed": not os.path.exists(out.get("path", ""))}),
        ))

        # 2. Application Control
        self.register(ToolSpec(
            name="open_app",
            description="Open a macOS application (native app first, web fallback if missing) and verify launch.",
            required_params=("app",),
            safety_tier="REVERSIBLE",
            timeout_sec=8.0,
            execute_fn=self._exec_open_app,
            verify_fn=self._verify_open_app,
        ))

        self.register(ToolSpec(
            name="close_app",
            description="Close a running macOS application and verify it exited.",
            required_params=("app",),
            safety_tier="REVERSIBLE",
            timeout_sec=8.0,
            execute_fn=self._exec_close_app,
            verify_fn=self._verify_close_app,
        ))

        self.register(ToolSpec(
            name="switch_app",
            description="Bring a running macOS application to the foreground.",
            required_params=("app",),
            safety_tier="REVERSIBLE",
            timeout_sec=6.0,
            execute_fn=self._exec_switch_app,
            verify_fn=lambda _p, out: (bool(out.get("activated")), {"activated": bool(out.get("activated")), "app": out.get("app")}),
        ))

        self.register(ToolSpec(
            name="list_running_apps",
            description="List visible running macOS applications.",
            required_params=(),
            safety_tier="READ_ONLY",
            timeout_sec=6.0,
            execute_fn=self._exec_list_running_apps,
            verify_fn=lambda _p, out: (isinstance(out.get("apps"), list), {"count": len(out.get("apps", []))}),
        ))

        # 3. Reminders (verified by re-reading persisted JSON)
        self.register(ToolSpec(
            name="create_reminder",
            description="Save a reminder to persistent storage and verify it persists on disk.",
            required_params=("text",),
            safety_tier="REVERSIBLE",
            timeout_sec=5.0,
            execute_fn=self._exec_create_reminder,
            verify_fn=self._verify_reminder_saved,
        ))

        # 4. System Info & Battery
        self.register(ToolSpec(
            name="battery_status",
            description="Read actual macOS battery level via pmset.",
            required_params=(),
            safety_tier="READ_ONLY",
            timeout_sec=5.0,
            execute_fn=self._exec_battery_status,
            verify_fn=lambda _p, out: (bool(out.get("battery")), {"battery": out.get("battery")}),
        ))

        self.register(ToolSpec(
            name="system_volume",
            description="Mute, unmute, or change macOS output volume and verify via AppleScript.",
            required_params=("action",),
            safety_tier="REVERSIBLE",
            timeout_sec=5.0,
            execute_fn=self._exec_system_volume,
            verify_fn=lambda _p, out: (out.get("verified_state") is True, {"volume": out.get("volume"), "muted": out.get("muted")}),
        ))

        # 5. Browser / Search (honestly marks UNVERIFIED if browser open cannot confirm page load)
        self.register(ToolSpec(
            name="open_website",
            description="Open a website URL in the default browser.",
            required_params=("url",),
            safety_tier="REVERSIBLE",
            timeout_sec=6.0,
            execute_fn=self._exec_open_website,
            verify_fn=lambda _p, out: (bool(out.get("opened")), {"url": out.get("url"), "note": "OS accepted open request; browser page load is not directly observable."}),
        ))

        # 6. Notes
        self.register(ToolSpec(
            name="create_note",
            description="Save a personal note file to Data/notes and verify its contents on disk.",
            required_params=("title", "content"),
            safety_tier="REVERSIBLE",
            timeout_sec=5.0,
            execute_fn=self._exec_create_note,
            verify_fn=self._verify_file_content,
        ))

        # 7. External Communication (honestly unsupported without authorized integration)
        self.register(ToolSpec(
            name="send_external_message",
            description="Send an email or WhatsApp message (requires authorized API integration & user confirmation).",
            required_params=("channel", "recipient", "message"),
            safety_tier="EXTERNAL_SIDE_EFFECT",
            timeout_sec=10.0,
            execute_fn=lambda p: {
                "ok": False,
                "status": STATUS_FAILED,
                "error": "integration_not_configured",
                "message": f"I don't have an authorized {p.get('channel')} sending integration connected yet, so I haven't sent any message.",
            },
            verify_fn=lambda _p, _out: (False, {"reason": "no_authorized_integration"}),
        ))

    # ---------- Tool Implementations ----------

    def _exec_create_folder(self, params: dict[str, Any]) -> dict[str, Any]:
        target = self.resolve_user_path(params["path"], params.get("location", ""))
        if not self.is_path_allowed(target):
            raise PermissionError(f"Path outside allowed directories: {target}")
        if os.path.isdir(target):
            return {"ok": True, "path": target, "duplicate": True, "message": f"That folder already exists at {target}."}
        os.makedirs(target, exist_ok=True)
        return {"ok": True, "path": target, "duplicate": False, "message": f"Created folder at {target}."}

    def _exec_create_file(self, params: dict[str, Any]) -> dict[str, Any]:
        target = self.resolve_user_path(params["path"], params.get("location", ""))
        if not self.is_path_allowed(target):
            raise PermissionError(f"Path outside allowed directories: {target}")
        overwrite = bool(params.get("overwrite", False))
        if os.path.exists(target) and not overwrite:
            return {"ok": True, "path": target, "duplicate": True, "expected_content": params["content"], "message": f"File already exists at {target}; I didn't overwrite it."}
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(str(params["content"]))
        return {"ok": True, "path": target, "duplicate": False, "expected_content": str(params["content"]), "message": f"Created file at {target}."}

    def _verify_file_content(self, params: dict[str, Any], out: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        path = out.get("path", "")
        if not path or not os.path.isfile(path):
            return (False, {"exists": False, "path": path})
        with open(path, "r", encoding="utf-8") as f:
            actual = f.read()
        expected = str(out.get("expected_content", params.get("content", "")))
        if out.get("duplicate"):
            return (True, {"exists": True, "duplicate": True, "bytes": len(actual.encode("utf-8"))})
        match = (actual == expected)
        return (match, {"exists": True, "content_matches": match, "bytes": len(actual.encode("utf-8"))})

    def _exec_read_file(self, params: dict[str, Any]) -> dict[str, Any]:
        target = self.resolve_user_path(params["path"], params.get("location", ""))
        if not self.is_path_allowed(target):
            raise PermissionError(f"Path outside allowed directories: {target}")
        if not os.path.isfile(target):
            return {"ok": False, "error": "file_not_found", "message": f"I couldn't find {target}."}
        with open(target, "r", encoding="utf-8", errors="replace") as f:
            content = f.read(16000)
        return {"ok": True, "path": target, "content": content, "bytes": len(content.encode("utf-8"))}

    def _exec_rename_file(self, params: dict[str, Any]) -> dict[str, Any]:
        src = self.resolve_user_path(params["src"], params.get("location", ""))
        if not self.is_path_allowed(src):
            raise PermissionError(f"Source path outside allowed directories: {src}")
        if not os.path.exists(src):
            return {"ok": False, "error": "not_found", "message": f"Couldn't find {src} to rename."}
        new_name = os.path.basename(str(params["new_name"]).strip())
        dst = os.path.realpath(os.path.join(os.path.dirname(src), new_name))
        if not self.is_path_allowed(dst):
            raise PermissionError(f"Destination outside allowed directories: {dst}")
        if os.path.exists(dst):
            return {"ok": False, "error": "already_exists", "message": f"{new_name} already exists there."}
        shutil.move(src, dst)
        return {"ok": True, "src": src, "dst": dst, "message": f"Renamed to {new_name}."}

    def _exec_search_files(self, params: dict[str, Any]) -> dict[str, Any]:
        q = str(params["query"]).strip().lower()
        matches: list[str] = []
        for root in self.allowed_roots:
            if not os.path.isdir(root):
                continue
            for dp, _, fns in os.walk(root):
                if "node_modules" in dp or ".git" in dp or ".next" in dp:
                    continue
                for fn in fns:
                    if q in fn.lower():
                        matches.append(os.path.join(dp, fn))
                        if len(matches) >= 25:
                            return {"ok": True, "matches": matches}
        return {"ok": True, "matches": matches}

    def _exec_delete_file(self, params: dict[str, Any]) -> dict[str, Any]:
        target = self.resolve_user_path(params["path"], params.get("location", ""))
        if not self.is_path_allowed(target):
            raise PermissionError(f"Path outside allowed directories: {target}")
        if not os.path.exists(target):
            return {"ok": False, "error": "not_found", "message": f"{target} wasn't found."}
        if os.path.isdir(target):
            shutil.rmtree(target)
        else:
            os.remove(target)
        return {"ok": True, "path": target, "message": f"Deleted {target}."}

    def _exec_open_app(self, params: dict[str, Any]) -> dict[str, Any]:
        from BACKEND.Automation import WEB_FALLBACKS, resolve_app_name
        raw = str(params["app"]).strip()
        resolved = resolve_app_name(raw)
        if platform.system() != "Darwin":
            return {"ok": False, "error": "unsupported_os", "message": "Opening macOS apps is only supported on macOS."}
        res = subprocess.run(["open", "-a", resolved], capture_output=True, text=True, timeout=6)
        if res.returncode == 0:
            return {"ok": True, "app": resolved, "mode": "native", "message": f"Opened {resolved}."}
        key = raw.lower()
        if key in WEB_FALLBACKS:
            webopen_ok = webbrowser.open(WEB_FALLBACKS[key])
            return {
                "ok": bool(webopen_ok),
                "app": resolved,
                "url": WEB_FALLBACKS[key],
                "mode": "web",
                "status": STATUS_UNVERIFIED if webopen_ok else STATUS_FAILED,
                "message": f"Opened {resolved} in your browser ({WEB_FALLBACKS[key]}).",
            }
        return {"ok": False, "error": (res.stderr or "app_not_found").strip(), "message": f"I couldn't find or open {resolved} on your Mac."}

    def _verify_open_app(self, _params: dict[str, Any], out: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        if out.get("mode") == "web":
            return (False, {"mode": "web", "note": "Browser launch request sent; final tab load not verified."})
        app = out.get("app", "")
        if not app or platform.system() != "Darwin":
            return (False, {"app": app})
        time.sleep(0.35)
        chk = subprocess.run(
            ["osascript", "-e", f'tell application "System Events" to (name of processes) contains "{app}"'],
            capture_output=True,
            text=True,
            timeout=4,
        )
        running = chk.returncode == 0 and "true" in chk.stdout.lower()
        return (running, {"app": app, "running": running})

    def _exec_close_app(self, params: dict[str, Any]) -> dict[str, Any]:
        from BACKEND.Automation import resolve_app_name
        resolved = resolve_app_name(str(params["app"]).strip())
        if platform.system() != "Darwin":
            return {"ok": False, "error": "unsupported_os", "message": "Only supported on macOS."}
        res = subprocess.run(["osascript", "-e", f'tell application "{resolved}" to quit'], capture_output=True, text=True, timeout=5)
        if res.returncode != 0:
            pk = subprocess.run(["pkill", "-if", resolved], capture_output=True, timeout=4)
            if pk.returncode != 0:
                return {"ok": False, "error": "not_running_or_denied", "message": f"Couldn't close {resolved} — it may not be open."}
        return {"ok": True, "app": resolved, "message": f"Closed {resolved}."}

    def _verify_close_app(self, _params: dict[str, Any], out: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        app = out.get("app", "")
        time.sleep(0.3)
        chk = subprocess.run(
            ["osascript", "-e", f'tell application "System Events" to (name of processes) contains "{app}"'],
            capture_output=True,
            text=True,
            timeout=4,
        )
        if chk.returncode != 0:
            return (False, {"app": app, "verify_error": chk.stderr.strip()})
        closed = "false" in chk.stdout.lower()
        return (closed, {"app": app, "closed": closed})

    def _exec_switch_app(self, params: dict[str, Any]) -> dict[str, Any]:
        from BACKEND.Automation import resolve_app_name
        resolved = resolve_app_name(str(params["app"]).strip())
        res = subprocess.run(["osascript", "-e", f'tell application "{resolved}" to activate'], capture_output=True, text=True, timeout=5)
        return {"ok": res.returncode == 0, "app": resolved, "activated": res.returncode == 0, "error": res.stderr.strip()}

    def _exec_list_running_apps(self, _params: dict[str, Any]) -> dict[str, Any]:
        res = subprocess.run(
            ["osascript", "-e", 'tell application "System Events" to get name of every process whose background only is false'],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode != 0:
            return {"ok": False, "error": res.stderr.strip(), "message": "Couldn't read running applications."}
        apps = [a.strip() for a in res.stdout.split(",") if a.strip()]
        return {"ok": True, "apps": apps, "message": f"Running apps: {', '.join(apps[:8])}."}

    def _exec_create_reminder(self, params: dict[str, Any]) -> dict[str, Any]:
        text = str(params["text"]).strip()
        due = str(params.get("due") or "").strip()
        os.makedirs(os.path.dirname(self.reminders_file), exist_ok=True)
        existing: list[dict[str, Any]] = []
        if os.path.exists(self.reminders_file):
            try:
                with open(self.reminders_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    existing = data
            except Exception:
                existing = []
        # Duplicate check
        for item in existing:
            if not item.get("done") and item.get("text", "").strip().lower() == text.lower() and item.get("due", "").strip().lower() == due.lower():
                return {"ok": True, "reminder": item, "duplicate": True, "message": f"That reminder is already saved: {text}."}
        entry = {
            "id": str(int(time.time() * 1000)),
            "text": text,
            "due": due,
            "done": False,
            "created_at": _now_iso(),
        }
        existing.append(entry)
        with open(self.reminders_file, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)
        return {"ok": True, "reminder": entry, "duplicate": False, "message": f"Saved reminder: {text}" + (f" ({due})" if due else "") + "."}

    def _verify_reminder_saved(self, _params: dict[str, Any], out: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        rem = out.get("reminder") or {}
        rid = str(rem.get("id") or "")
        if not rid or not os.path.exists(self.reminders_file):
            return (False, {"found": False})
        with open(self.reminders_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        found = any(str(item.get("id")) == rid for item in data)
        return (found, {"found": found, "id": rid, "file": self.reminders_file})

    def _exec_battery_status(self, _params: dict[str, Any]) -> dict[str, Any]:
        out = subprocess.check_output(["pmset", "-g", "batt"], text=True, timeout=4)
        m = re.search(r"(\d+%)", out)
        if not m:
            return {"ok": False, "error": "parse_failed", "message": "Couldn't read battery percentage."}
        return {"ok": True, "battery": m.group(1), "message": f"Your Mac battery is at {m.group(1)}."}

    def _exec_system_volume(self, params: dict[str, Any]) -> dict[str, Any]:
        action = str(params["action"]).strip().lower()
        scripts = {
            "mute": "set volume with output muted",
            "unmute": "set volume without output muted",
            "volume_up": "set volume output volume ((output volume of (get volume settings)) + 10)",
            "volume_down": "set volume output volume ((output volume of (get volume settings)) - 10)",
        }
        if action not in scripts:
            return {"ok": False, "error": "invalid_volume_action", "message": f"Unsupported volume action: {action}."}
        res = subprocess.run(["osascript", "-e", scripts[action]], capture_output=True, text=True, timeout=4)
        if res.returncode != 0:
            return {"ok": False, "error": res.stderr.strip(), "message": "Couldn't adjust volume."}
        chk = subprocess.run(["osascript", "-e", "get volume settings"], capture_output=True, text=True, timeout=4)
        txt = chk.stdout.strip()
        muted = "output muted:true" in txt
        vm = re.search(r"output volume:(\d+)", txt)
        vol = int(vm.group(1)) if vm else None
        ok_state = (muted if action == "mute" else (not muted if action == "unmute" else vol is not None))
        return {"ok": True, "volume": vol, "muted": muted, "verified_state": ok_state, "message": f"Volume updated ({'muted' if muted else str(vol) + '%'})."}

    def _exec_open_website(self, params: dict[str, Any]) -> dict[str, Any]:
        url = str(params["url"]).strip()
        if not url.startswith(("http://", "https://")):
            url = f"https://{url}"
        opened = webbrowser.open(url)
        return {
            "ok": bool(opened),
            "url": url,
            "opened": bool(opened),
            "status": STATUS_UNVERIFIED if opened else STATUS_FAILED,
            "message": f"I've sent the request to open {url} in your browser, though I can't verify the final page load yet.",
        }

    def _exec_create_note(self, params: dict[str, Any]) -> dict[str, Any]:
        os.makedirs(self.notes_dir, exist_ok=True)
        safe = "".join(c for c in str(params["title"]).lower().replace(" ", "_") if c.isalnum() or c in ("-", "_")) or "note"
        path = os.path.realpath(os.path.join(self.notes_dir, f"{safe}.txt"))
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(params["content"]))
        return {"ok": True, "path": path, "expected_content": str(params["content"]), "message": f"Saved note '{params['title']}'."}


tool_registry = ToolRegistry()
