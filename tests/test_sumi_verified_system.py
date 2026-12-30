# tests/test_sumi_verified_system.py
"""
Real Integration Test Suite for:
- SUMI Personal Knowledge System (idempotent TXT ingestion, duplicate/conflict detection,
  selective context retrieval, update, delete, backup/restore)
- SUMI Verified Automation Engine (all 10 mandatory tests in isolated temp dirs + mocks)
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from unittest.mock import patch

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from BACKEND.action_audit import (
    STATUS_AWAITING_CONFIRM,
    STATUS_FAILED,
    STATUS_PARTIAL,
    STATUS_SUCCEEDED,
    STATUS_UNVERIFIED,
    ActionAuditLogger,
)
from BACKEND.personal_knowledge import PersonalKnowledgeStore
from BACKEND.tool_registry import ToolRegistry, ToolSpec


def run_all_tests() -> None:
    passed = 0
    failed = 0

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1
            print(f"  PASS  {name}")
        else:
            failed += 1
            print(f"  FAIL  {name} -- {detail}")

    with tempfile.TemporaryDirectory(prefix="sumi_test_") as tmp:
        allowed_dir = os.path.join(tmp, "workspace")
        os.makedirs(allowed_dir, exist_ok=True)
        outside_dir = os.path.join(tmp, "forbidden")
        os.makedirs(outside_dir, exist_ok=True)
        rem_file = os.path.join(tmp, "reminders.json")
        notes_dir = os.path.join(tmp, "notes")
        audit_dir = os.path.join(tmp, "audit")

        audit = ActionAuditLogger(audit_dir=audit_dir)
        reg = ToolRegistry(
            allowed_roots=[allowed_dir],
            reminders_file=rem_file,
            notes_dir=notes_dir,
            audit=audit,
        )

        # ---- TEST 1: Create a folder & verify it exists ----
        folder_path = os.path.join(allowed_dir, "My Projects")
        r1 = reg.execute("create_folder", {"path": folder_path}, user_request="Create folder My Projects")
        check("TEST 1: create_folder verified exists", r1.status == STATUS_SUCCEEDED and r1.verified and os.path.isdir(folder_path), str(r1))

        # ---- TEST 2: Create a text file & verify its contents ----
        file_path = os.path.join(folder_path, "notes.txt")
        content = "Hello SUMI verified test!"
        r2 = reg.execute("create_file", {"path": file_path, "content": content}, user_request="Create notes.txt")
        disk_text = open(file_path, encoding="utf-8").read() if os.path.exists(file_path) else ""
        check("TEST 2: create_file verified content", r2.status == STATUS_SUCCEEDED and r2.verified and disk_text == content, str(r2))

        # ---- TEST 3: Rename a file & verify new name ----
        r3 = reg.execute("rename_file", {"src": file_path, "new_name": "renamed.txt"}, user_request="Rename notes.txt")
        renamed_path = os.path.join(folder_path, "renamed.txt")
        check("TEST 3: rename_file verified", r3.status == STATUS_SUCCEEDED and r3.verified and os.path.isfile(renamed_path) and not os.path.exists(file_path), str(r3))

        # ---- TEST 4: Open a supported app (mocked subprocess + verified process check) ----
        class FakeProc:
            def __init__(self, rc: int, out: str = "", err: str = ""):
                self.returncode = rc
                self.stdout = out
                self.stderr = err

        def fake_subproc(cmd, **_kw):
            if cmd[:2] == ["open", "-a"]:
                return FakeProc(0)
            if cmd[0] == "osascript":
                return FakeProc(0, "true\n")
            return FakeProc(1)

        with patch("BACKEND.tool_registry.subprocess.run", side_effect=fake_subproc):
            r4 = reg.execute("open_app", {"app": "whatsapp"}, user_request="Open WhatsApp")
        check("TEST 4: open_app launch + observable state verified", r4.status == STATUS_SUCCEEDED and r4.verified and r4.verification.get("running") is True, str(r4))

        # ---- TEST 5: Create reminder, instantiate fresh backend store, verify persistence ----
        r5 = reg.execute("create_reminder", {"text": "Finish AI assignment", "due": "8 PM"}, user_request="Remind me at 8 PM")
        reloaded = json.load(open(rem_file, encoding="utf-8"))
        check("TEST 5: reminder persists across restart", r5.status == STATUS_SUCCEEDED and r5.verified and any(x["text"] == "Finish AI assignment" for x in reloaded), str(r5))

        # ---- TEST 6: Attempt operation outside permitted directory -> denied ----
        bad_path = os.path.join(outside_dir, "hack.txt")
        r6 = reg.execute("create_file", {"path": bad_path, "content": "nope"}, user_request="Write forbidden file")
        check("TEST 6: permission denied properly reported", r6.status == STATUS_FAILED and not r6.verified and not os.path.exists(bad_path), str(r6))

        # ---- TEST 7: Simulate API / tool timeout -> never claims success ----
        def slow_fn(_p):
            time.sleep(0.5)
            return {"ok": True}

        reg.register(ToolSpec(
            name="slow_test_tool",
            description="Timeout simulation tool",
            required_params=(),
            safety_tier="REVERSIBLE",
            timeout_sec=0.1,
            execute_fn=slow_fn,
            verify_fn=lambda _p, _o: (True, {}),
        ))
        r7 = reg.execute("slow_test_tool", {}, user_request="Run slow op")
        check("TEST 7: timeout fails honestly", r7.status == STATUS_FAILED and not r7.verified and "timeout" in r7.error, str(r7))

        # ---- TEST 8: Partial multi-step operation -> PARTIALLY_COMPLETED ----
        multi = reg.execute_multi_step([
            ("create_folder", {"path": os.path.join(allowed_dir, "StepOne")}),
            ("create_folder", {"path": os.path.join(outside_dir, "StepTwoDenied")}),
        ], user_request="Multi-step test")
        check("TEST 8: multi-step reports PARTIALLY_COMPLETED", multi["status"] == STATUS_PARTIAL and multi["succeeded"] == 1 and multi["failed"] == 1, str(multi))

        # ---- TEST 9: Unsupported operation -> FAILED / unsupported ----
        r9 = reg.execute("teleport_laptop", {}, user_request="Teleport my Mac")
        r9b = reg.execute("send_external_message", {"channel": "whatsapp", "recipient": "friend", "message": "hi"}, confirmed=True)
        check("TEST 9: unsupported tool never claims success", r9.status == STATUS_FAILED and not r9.verified and r9b.status == STATUS_FAILED and not r9b.verified, f"{r9} / {r9b}")

        # ---- TEST 10: Repeat previously completed action -> duplicate handled cleanly ----
        r10 = reg.execute("create_folder", {"path": folder_path}, user_request="Create folder My Projects again")
        check("TEST 10: duplicate folder handled cleanly", r10.status == STATUS_SUCCEEDED and r10.verified and r10.duplicate is True, str(r10))

        # ---- BONUS SAFETY: Destructive delete requires confirmation gate ----
        r_del = reg.execute("delete_file", {"path": renamed_path}, user_request="Delete renamed.txt")
        check("SAFETY: destructive action awaits confirmation", r_del.status == STATUS_AWAITING_CONFIRM and os.path.isfile(renamed_path) and bool(r_del.confirmation_token), str(r_del))

        # ---- Audit log JSONL verification ----
        hist = audit.recent(limit=50, filename="execution_history.jsonl")
        fails = audit.recent(limit=50, filename="failed_actions.jsonl")
        pends = audit.recent(limit=50, filename="pending_actions.jsonl")
        check("AUDIT: JSONL logs persisted", len(hist) >= 10 and len(fails) >= 3 and len(pends) >= 1, f"hist={len(hist)} fails={len(fails)} pends={len(pends)}")

        # ---- Personal Knowledge System: TXT ingestion, idempotency, conflict, selective retrieval ----
        pk_dir = os.path.join(tmp, "PK")
        pk = PersonalKnowledgeStore(base_dir=pk_dir, seed_defaults=False)
        sample_txt = os.path.join(tmp, "about_me.txt")
        with open(sample_txt, "w", encoding="utf-8") as f:
            f.write("""# Education
College: ITER, SOA University
Branch: CSE

# Projects
- Building SUMI, a 3D personal AI companion.

# Preferences
- Favorite language: Python
- Maybe interested in robotics later.
""")
        ing1 = pk.ingest_txt_file(sample_txt)
        check("PK 1: TXT ingestion extracts and categorizes", ing1["ok"] and ing1["facts_stored"] == 5 and "education" in ing1["categories_populated"], str(ing1))
        ing2 = pk.ingest_txt_file(sample_txt)
        check("PK 2: re-import is idempotent (no duplicates)", ing2.get("status") == "already_ingested", str(ing2))
        conf = pk.add_fact("College: Some Other College", category="education", attr_key="college", source="test")
        check("PK 3: conflict detection flags conflicting college", conf["status"] == "conflict" and conf["conflict"] is not None, str(conf))
        rel = pk.retrieve_relevant("Tell me about my college exams")
        check("PK 4: selective retrieval returns relevant facts", any("ITER" in it["fact"] for it in rel), str(rel))
        upd = pk.update_fact("Favorite language", "Favorite language: Python and TypeScript")
        check("PK 5: update_fact modifies saved fact", upd["ok"] is True, str(upd))
        dl = pk.delete_fact("robotics")
        check("PK 6: delete_fact removes saved fact", dl["ok"] is True and dl["deleted"] == 1, str(dl))
        bak = pk.backup(os.path.join(tmp, "pk_bak"))
        check("PK 7: backup creates valid snapshot", os.path.isdir(bak) and os.path.isfile(os.path.join(bak, "education.json")), bak)

    print(f"\nSUMMARY: {passed} passed, {failed} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    run_all_tests()
