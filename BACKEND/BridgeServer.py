# BACKEND/BridgeServer.py
"""
Unified MITO Companion Server:
- WebSocket server on 0.0.0.0:8765 (live state sync + commands + chat for macOS, iOS, and PWA)
- HTTP server on 0.0.0.0:8080 (serves iPhone PWA, Range-capable character videos, REST API)
- Optional HTTPS server on 0.0.0.0:8443 (auto-generated LAN TLS cert for iPhone Safari mic access)
"""

from __future__ import annotations

import asyncio
import datetime
import ipaddress
import json
import mimetypes
import os
import socket
import threading
import time
from typing import Any, Optional

from flask import Flask, Response, jsonify, request, send_file, send_from_directory
import websockets  # type: ignore

from BACKEND.AssistantService import (
    add_reminder,
    delete_reminder,
    get_greeting,
    load_memory,
    load_reminders,
    process_message,
    save_memory,
    synthesize_tts_file,
    toggle_reminder,
)
from BACKEND.StateManager import state_manager

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IPHONE_APP_DIR = os.path.join(PROJECT_ROOT, "iPhoneApp")
RESOURCES_DIR = os.path.join(PROJECT_ROOT, "Resources")
MOBILE_RESOURCES_DIR = os.path.join(RESOURCES_DIR, "mobile")
CERTS_DIR = os.path.join(PROJECT_ROOT, "Data", "certs")

WS_HOST = os.environ.get("MITO_HOST", "0.0.0.0")
WS_PORT = int(os.environ.get("MITO_WS_PORT", "8765"))
WSS_PORT = int(os.environ.get("MITO_WSS_PORT", "8766"))
HTTP_PORT = int(os.environ.get("MITO_HTTP_PORT", "8080"))
HTTPS_PORT = int(os.environ.get("MITO_HTTPS_PORT", "8443"))

CONNECTED_CLIENTS: set[Any] = set()
SERVER_LOOP: Optional[asyncio.AbstractEventLoop] = None
_SERVER_STARTED = False
_START_LOCK = threading.Lock()


def get_lan_ip() -> str:
    """Detect the primary LAN IP address so the user can open MITO from their iPhone."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


def ensure_lan_tls_cert() -> Optional[tuple[str, str]]:
    """Generate a self-signed TLS cert with SANs for localhost and the Mac's LAN IP."""
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
    except ImportError:
        print("[MITO HTTPS] cryptography package unavailable; skipping HTTPS server.")
        return None

    os.makedirs(CERTS_DIR, exist_ok=True)
    cert_path = os.path.join(CERTS_DIR, "mito-lan.crt")
    key_path = os.path.join(CERTS_DIR, "mito-lan.key")
    lan_ip = get_lan_ip()

    # Reuse existing valid cert if it already exists
    if os.path.exists(cert_path) and os.path.exists(key_path):
        try:
            with open(cert_path, "rb") as f:
                existing = x509.load_pem_x509_certificate(f.read())
            san_ext = existing.extensions.get_extension_for_class(x509.SubjectAlternativeName)
            san_ips: list[str] = [str(ip) for ip in san_ext.value.get_values_for_type(x509.IPAddress)]
            not_after = getattr(existing, "not_valid_after_utc", None)
            if not_after is None:
                not_after = existing.not_valid_after.replace(tzinfo=datetime.timezone.utc)
            if lan_ip in san_ips and not_after > datetime.datetime.now(datetime.timezone.utc):
                return (cert_path, key_path)
        except Exception:
            pass

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "MITO Companion Local"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "MITO"),
    ])

    sans: list[x509.GeneralName] = [
        x509.DNSName("localhost"),
        x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
    ]
    try:
        hostname = socket.gethostname()
        if hostname:
            sans.append(x509.DNSName(hostname))
            if not hostname.endswith(".local"):
                sans.append(x509.DNSName(f"{hostname}.local"))
    except Exception:
        pass
    try:
        ip_obj = ipaddress.IPv4Address(lan_ip)
        if lan_ip != "127.0.0.1":
            sans.append(x509.IPAddress(ip_obj))
    except Exception:
        pass

    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName(sans), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )

    with open(key_path, "wb") as f:
        f.write(
            key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))

    print(f"[MITO HTTPS] Generated local TLS cert for {lan_ip} -> {cert_path}")
    return (cert_path, key_path)


# ============================================================
# WEBSOCKET SERVER
# ============================================================

def _make_state_payload(snapshot: dict) -> dict:
    return {
        "type": "state_update",
        "state": snapshot["state"],
        "label": snapshot["label"],
        "mood": snapshot["mood"],
        "is_awake": snapshot["is_awake"],
        "timestamp": snapshot["timestamp"],
        "data": {
            "text": snapshot["label"],
            "mood": snapshot["mood"],
            "is_awake": snapshot["is_awake"],
        },
    }


async def _send_to_all(data: dict) -> None:
    if not CONNECTED_CLIENTS:
        return
    message = json.dumps(data, ensure_ascii=False)
    clients = list(CONNECTED_CLIENTS)
    results = await asyncio.gather(
        *[client.send(message) for client in clients],
        return_exceptions=True,
    )
    for client, res in zip(clients, results):
        if isinstance(res, Exception):
            CONNECTED_CLIENTS.discard(client)


def broadcast_json(payload: dict) -> None:
    if SERVER_LOOP and SERVER_LOOP.is_running():
        asyncio.run_coroutine_threadsafe(_send_to_all(payload), SERVER_LOOP)


def broadcast_state(state_name: str, text_message: Optional[str] = None) -> None:
    """Backwards-compatible broadcast helper used by legacy backend modules."""
    if not state_name:
        return
    key = state_name.strip().lower()
    if key == "label":
        if text_message is not None:
            broadcast_json({
                "type": "text_update",
                "text": text_message,
                "timestamp": time.time(),
            })
        return
    payload = {
        "type": "state_update",
        "state": key,
        "label": text_message if text_message is not None else f"MITO is {key}",
        "is_awake": key != "sleeping",
        "data": {
            "text": text_message if text_message is not None else f"MITO is {key}",
        },
        "timestamp": time.time(),
    }
    broadcast_json(payload)


def _on_state_change(snapshot: dict) -> None:
    broadcast_json(_make_state_payload(snapshot))


# Subscribe once so every state_manager update broadcasts live to Mac + iPhone
state_manager.subscribe(_on_state_change)


async def _handle_ws_command(websocket, data: dict) -> None:
    msg_type = data.get("type", "command")
    action = (data.get("action") or "").lower().strip()
    payload = data.get("payload") or {}

    if msg_type == "ping" or action == "ping":
        await websocket.send(json.dumps({"type": "pong", "timestamp": time.time()}))
        return

    if action == "sleep":
        reply = "Okay, main so rahi hu. Jab bhi chahiye, bas Hey Sumi bolna ya mujhe tap kar dena."
        state_manager.set_state("sleeping", label="Sleeping... Tap or say Hey Sumi", mood="calm")
        await websocket.send(json.dumps({
            "type": "chat_reply",
            "reply": reply,
            "state": "sleeping",
            "is_awake": False,
            "action": "sleep",
            "timestamp": time.time(),
        }))
    elif action == "wake" or action == "greet":
        greeting = get_greeting()
        state_manager.set_state("happy", label=greeting, mood="happy")
        await websocket.send(json.dumps({
            "type": "chat_reply",
            "reply": greeting,
            "state": "happy",
            "is_awake": True,
            "action": "greet",
            "timestamp": time.time(),
        }))
    elif action == "set_state":
        new_state = payload.get("state") or data.get("state") or "idle"
        label = payload.get("label") or data.get("label")
        state_manager.set_state(new_state, label=label)
    elif action == "chat" or msg_type == "chat":
        text = payload.get("text") or data.get("text") or ""
        source = payload.get("source") or data.get("source") or "ws"
        if text:
            result = await asyncio.to_thread(process_message, str(text), str(source))
            reply_packet = {"type": "chat_reply", **result}
            await _send_to_all(reply_packet)
    elif action == "get_status":
        await websocket.send(json.dumps(_make_state_payload(state_manager.get_snapshot())))


async def ws_handler(websocket, path=None):
    CONNECTED_CLIENTS.add(websocket)
    peer = getattr(websocket, "remote_address", "client")
    print(f"[MITO BridgeServer] WebSocket client connected: {peer}")
    try:
        # Push current state immediately upon connection
        await websocket.send(json.dumps(_make_state_payload(state_manager.get_snapshot())))
        async for message in websocket:
            if not isinstance(message, str):
                continue
            try:
                data = json.loads(message)
                await _handle_ws_command(websocket, data)
            except json.JSONDecodeError:
                await websocket.send(json.dumps({"type": "error", "message": "Invalid JSON"}))
            except Exception as e:
                print(f"[MITO BridgeServer] WS message error: {e}")
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        CONNECTED_CLIENTS.discard(websocket)
        print(f"[MITO BridgeServer] WebSocket client disconnected: {peer}")


def _run_ws_server(ssl_ctx: Optional[tuple[str, str]] = None) -> None:
    global SERVER_LOOP
    SERVER_LOOP = asyncio.new_event_loop()
    asyncio.set_event_loop(SERVER_LOOP)

    async def main():
        servers = [
            websockets.serve(ws_handler, WS_HOST, WS_PORT, ping_interval=25, ping_timeout=20)
        ]
        if ssl_ctx:
            import ssl
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(certfile=ssl_ctx[0], keyfile=ssl_ctx[1])
            servers.append(
                websockets.serve(ws_handler, WS_HOST, WSS_PORT, ssl=ctx, ping_interval=25, ping_timeout=20)
            )

        async def _hold(cm, label):
            try:
                async with cm:
                    print(f"[MITO BridgeServer] {label}")
                    await asyncio.Future()
            except OSError as e:
                print(f"[MITO BridgeServer] {label} bind error: {e}")

        tasks = [_hold(servers[0], f"WebSocket listening on ws://{WS_HOST}:{WS_PORT}")]
        if len(servers) > 1:
            tasks.append(_hold(servers[1], f"Secure WebSocket listening on wss://{WS_HOST}:{WSS_PORT}"))
        await asyncio.gather(*tasks)

    try:
        SERVER_LOOP.run_until_complete(main())
    except OSError as e:
        print(f"[MITO BridgeServer] WebSocket server error: {e}")


# ============================================================
# FLASK HTTP / HTTPS SERVER FOR IPHONE PWA & REST API
# ============================================================

def create_flask_app() -> Flask:
    app = Flask(__name__, static_folder=None)

    @app.after_request
    def _add_headers(resp: Response) -> Response:
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE, OPTIONS"
        return resp

    @app.route("/api/<path:_any>", methods=["OPTIONS"])
    def _cors_preflight(_any: str):
        return ("", 204)

    @app.route("/api/health", methods=["GET"])
    def api_health():
        return jsonify({
            "ok": True,
            "name": "Sumi",
            "version": "2.0",
            "ws_port": WS_PORT,
            "http_port": HTTP_PORT,
            "https_port": HTTPS_PORT,
            "lan_ip": get_lan_ip(),
            "clients": len(CONNECTED_CLIENTS),
            **state_manager.get_snapshot(),
        })

    @app.route("/api/status", methods=["GET"])
    def api_status():
        return jsonify({
            "ok": True,
            **state_manager.get_snapshot(),
            "clients": len(CONNECTED_CLIENTS),
            "lan_ip": get_lan_ip(),
        })

    @app.route("/api/network", methods=["GET"])
    def api_network():
        ip = get_lan_ip()
        return jsonify({
            "lan_ip": ip,
            "http_url": f"http://{ip}:{HTTP_PORT}",
            "https_url": f"https://{ip}:{HTTPS_PORT}",
            "ws_url": f"ws://{ip}:{WS_PORT}",
            "cert_download": f"http://{ip}:{HTTP_PORT}/mito-lan.crt",
        })

    @app.route("/api/greeting", methods=["GET"])
    def api_greeting():
        name = request.args.get("name")
        wake = request.args.get("wake", "1") == "1"
        greeting = get_greeting(name)
        if wake:
            state_manager.set_state("happy", label=greeting, mood="happy")
        return jsonify({
            "ok": True,
            "greeting": greeting,
            "state": state_manager.get_state(),
            "is_awake": state_manager.is_awake,
            "timestamp": time.time(),
        })

    @app.route("/api/chat", methods=["POST"])
    def api_chat():
        data = request.get_json(silent=True) or {}
        text = str(data.get("text") or "").strip()
        source = str(data.get("source") or "iphone")
        if not text:
            return jsonify({"ok": False, "error": "Empty text"}), 400
        result = process_message(text, source=source)
        broadcast_json({"type": "chat_reply", **result})
        return jsonify({"ok": True, **result})

    @app.route("/api/command", methods=["POST"])
    def api_command():
        data = request.get_json(silent=True) or {}
        action = str(data.get("action") or "").lower().strip()
        if action == "sleep":
            reply = "Okay, main so rahi hu. Jab bhi chahiye, bas Hey Sumi bolna ya mujhe tap kar dena."
            state_manager.set_state("sleeping", label="Sleeping... Tap or say Hey Sumi", mood="calm")
            payload = {"ok": True, "action": "sleep", "reply": reply, **state_manager.get_snapshot()}
            broadcast_json({"type": "chat_reply", **payload})
            return jsonify(payload)
        if action in {"wake", "greet"}:
            greeting = get_greeting()
            state_manager.set_state("happy", label=greeting, mood="happy")
            payload = {"ok": True, "action": "wake", "reply": greeting, **state_manager.get_snapshot()}
            broadcast_json({"type": "chat_reply", **payload})
            return jsonify(payload)
        if action == "set_state":
            st = str(data.get("state") or "idle")
            label = data.get("label")
            ok = state_manager.set_state(st, label=label)
            return jsonify({"ok": ok, **state_manager.get_snapshot()})
        return jsonify({"ok": False, "error": f"Unknown action: {action}"}), 400

    @app.route("/api/tts", methods=["POST", "GET"])
    def api_tts():
        if request.method == "POST":
            data = request.get_json(silent=True) or {}
            text = str(data.get("text") or "").strip()
            emotion = str(data.get("emotion") or "casual").strip()
        else:
            text = (request.args.get("text") or "").strip()
            emotion = (request.args.get("emotion") or "casual").strip()
        if not text:
            return jsonify({"ok": False, "error": "Missing text"}), 400
        result = synthesize_tts_file(text, emotion=emotion)
        if not result:
            return jsonify({"ok": False, "fallback": "device_tts"}), 503
        file_path, mime_type = result
        return send_file(file_path, mimetype=mime_type, conditional=True)

    @app.route("/api/places", methods=["GET", "POST", "DELETE"])
    def api_places():
        from BACKEND.location_intelligence import delete_place, list_places, remember_place
        if request.method == "GET":
            return jsonify({"ok": True, "places": list_places()})
        data = request.get_json(silent=True) or {}
        if request.method == "DELETE":
            ok = delete_place(str(data.get("name") or ""))
            return jsonify({"ok": ok, "places": list_places()})
        rec = remember_place(
            str(data.get("name") or ""),
            category=str(data.get("category") or "other"),
            note=str(data.get("note") or ""),
            city=str(data.get("city") or ""),
        )
        return jsonify({"ok": bool(rec), "place": rec, "places": list_places()})

    @app.route("/api/shopping", methods=["GET", "POST", "DELETE"])
    def api_shopping():
        from BACKEND.task_manager import add_shopping_item, clear_shopping_list, load_shopping_list, remove_shopping_item
        if request.method == "GET":
            return jsonify({"ok": True, "items": load_shopping_list()})
        data = request.get_json(silent=True) or {}
        if request.method == "DELETE":
            if data.get("clear"):
                clear_shopping_list()
                return jsonify({"ok": True, "items": []})
            ok = remove_shopping_item(str(data.get("id") or ""))
            return jsonify({"ok": ok, "items": load_shopping_list()})
        text = str(data.get("text") or "").strip()
        if not text:
            return jsonify({"ok": False, "error": "Empty item"}), 400
        item = add_shopping_item(text)
        return jsonify({"ok": True, "item": item, "items": load_shopping_list()})

    @app.route("/api/memory/structured", methods=["GET", "POST", "DELETE"])
    def api_memory_structured():
        from BACKEND.personal_memory import delete_fact, load_structured_memory, remember_fact
        if request.method == "GET":
            return jsonify({"ok": True, "memory": load_structured_memory()})
        data = request.get_json(silent=True) or {}
        if request.method == "DELETE":
            ok = delete_fact(str(data.get("id") or ""))
            return jsonify({"ok": ok, "memory": load_structured_memory()})
        item = remember_fact(str(data.get("text") or ""), category=str(data.get("category") or "long_term"))
        return jsonify({"ok": bool(item), "item": item, "memory": load_structured_memory()})

    @app.route("/api/knowledge", methods=["GET", "POST", "DELETE"])
    def api_knowledge():
        from BACKEND.personal_knowledge import personal_knowledge
        if request.method == "GET":
            q = (request.args.get("q") or "").strip()
            return jsonify({
                "ok": True,
                "facts": personal_knowledge.retrieve_relevant(q) if q else personal_knowledge.all_facts(),
                "report": personal_knowledge.get_report(),
            })
        data = request.get_json(silent=True) or {}
        if request.method == "DELETE":
            return jsonify(personal_knowledge.delete_fact(str(data.get("id") or data.get("query") or "")))
        return jsonify(personal_knowledge.add_fact(
            str(data.get("fact") or data.get("text") or ""),
            category=data.get("category"),
            source=str(data.get("source") or "api"),
        ))

    @app.route("/api/knowledge/ingest", methods=["POST"])
    def api_knowledge_ingest():
        from BACKEND.personal_knowledge import personal_knowledge
        data = request.get_json(silent=True) or {}
        path = str(data.get("path") or "").strip()
        if not path:
            return jsonify({"ok": False, "error": "Missing 'path' to TXT file"}), 400
        return jsonify(personal_knowledge.ingest_txt_file(path, force_reimport=bool(data.get("force", False))))

    @app.route("/api/automation/tools", methods=["GET"])
    def api_automation_tools():
        from BACKEND.tool_registry import tool_registry
        tools = [
            {"name": s.name, "description": s.description, "required_params": list(s.required_params), "safety_tier": s.safety_tier}
            for s in tool_registry.tools.values()
        ]
        return jsonify({"ok": True, "tools": tools})

    @app.route("/api/automation/audit", methods=["GET"])
    def api_automation_audit():
        from BACKEND.action_audit import audit_logger
        limit = int(request.args.get("limit") or 25)
        kind = (request.args.get("kind") or "execution_history.jsonl").strip()
        if kind not in {"execution_history.jsonl", "failed_actions.jsonl", "pending_actions.jsonl"}:
            kind = "execution_history.jsonl"
        return jsonify({"ok": True, "records": audit_logger.recent(limit=limit, filename=kind)})

    @app.route("/api/automation/confirm", methods=["POST"])
    def api_automation_confirm():
        from BACKEND.tool_registry import tool_registry
        data = request.get_json(silent=True) or {}
        token = str(data.get("token") or "").strip()
        if not token:
            return jsonify({"ok": False, "error": "Missing confirmation token"}), 400
        res = tool_registry.confirm(token)
        return jsonify({"ok": res.verified, "action_result": res.to_dict()})

    @app.route("/api/proactive", methods=["GET"])
    def api_proactive():
        from BACKEND.task_manager import get_proactive_nudge, is_quiet_hours
        nudge = get_proactive_nudge(load_reminders())
        return jsonify({"ok": True, "quiet_hours": is_quiet_hours(), "message": nudge})

    @app.route("/api/conversation", methods=["GET"])
    def api_conversation():
        from BACKEND.conversation_state_machine import conversation_sm
        from BACKEND.conversation_manager import conversation_manager
        return jsonify({
            "ok": True,
            **conversation_sm.snapshot(),
            "last_topic": conversation_manager.last_topic,
            "last_place": conversation_manager.last_place,
        })

    @app.route("/api/memory", methods=["GET", "POST"])
    def api_memory():
        if request.method == "GET":
            return jsonify({"ok": True, "memory": load_memory()})
        data = request.get_json(silent=True) or {}
        memory = load_memory()
        if "nickname" in data and str(data["nickname"]).strip():
            memory["nickname"] = str(data["nickname"]).strip()
        if "mood" in data and str(data["mood"]).strip():
            memory["mood"] = str(data["mood"]).strip()
        if data.get("clear_history"):
            memory["history"] = []
        save_memory(memory)
        return jsonify({"ok": True, "memory": memory})

    @app.route("/api/screen", methods=["GET", "POST"])
    def api_screen():
        from BACKEND.ScreenAwareness import analyze_live_screen, get_frontmost_context, get_open_windows_summary
        from BACKEND.AssistantService import _get_env
        if request.method == "GET":
            return jsonify({
                "ok": True,
                "active": get_frontmost_context(),
                "windows": get_open_windows_summary(),
            })
        data = request.get_json(silent=True) or {}
        question = str(data.get("question") or "What am I doing on my screen right now?").strip()
        mem = load_memory()
        owner_name = str(mem.get("nickname") or _get_env("Username", "Master"))
        state_manager.set_state("thinking", label="Looking at your screen...")
        reply = analyze_live_screen(question, owner_name, _get_env("GEMINI_API_KEY"), _get_env("GroqAPIKey"))
        state_manager.set_state("speaking", label=reply)
        broadcast_json({"type": "chat_reply", "reply": reply, "state": "speaking", "is_awake": True, "action": "screen"})
        return jsonify({"ok": True, "reply": reply, "state": "speaking"})

    @app.route("/api/owner/enroll", methods=["POST"])
    def api_owner_enroll():
        from BACKEND.OwnerRecognition import enroll_owner
        from BACKEND.AssistantService import _get_env
        data = request.get_json(silent=True) or {}
        mem = load_memory()
        name = str(data.get("name") or mem.get("nickname") or _get_env("Username", "Master"))
        res = enroll_owner(name)
        if res.get("ok"):
            mem["nickname"] = res["name"]
            save_memory(mem)
            state_manager.set_state("happy", label=res["message"])
        return jsonify(res)

    @app.route("/api/owner/recognize", methods=["POST", "GET"])
    def api_owner_recognize():
        from BACKEND.OwnerRecognition import recognize_owner
        res = recognize_owner()
        state_manager.set_state("happy" if res.get("recognized") else "thinking", label=res["message"])
        return jsonify(res)

    @app.route("/api/reminders", methods=["GET", "POST"])
    def api_reminders():
        if request.method == "GET":
            return jsonify({"ok": True, "reminders": load_reminders()})
        data = request.get_json(silent=True) or {}
        text = str(data.get("text") or "").strip()
        if not text:
            return jsonify({"ok": False, "error": "Empty reminder"}), 400
        item = add_reminder(text, str(data.get("due") or ""))
        return jsonify({"ok": True, "reminder": item, "reminders": load_reminders()})

    @app.route("/api/reminders/<reminder_id>", methods=["PATCH", "DELETE"])
    def api_reminder_item(reminder_id: str):
        if request.method == "PATCH":
            item = toggle_reminder(reminder_id)
            if not item:
                return jsonify({"ok": False, "error": "Not found"}), 404
            return jsonify({"ok": True, "reminder": item, "reminders": load_reminders()})
        ok = delete_reminder(reminder_id)
        return jsonify({"ok": ok, "reminders": load_reminders()})

    # Character videos (prefers clean dark-bg mobile versions, falls back to Resources/*.mp4)
    @app.route("/media/<path:filename>", methods=["GET"])
    def serve_media(filename: str):
        safe_name = os.path.basename(filename)
        candidates = [
            os.path.join(RESOURCES_DIR, "sumi", "sprites", safe_name),
            os.path.join(MOBILE_RESOURCES_DIR, safe_name),
            os.path.join(MOBILE_RESOURCES_DIR, safe_name.capitalize()),
            os.path.join(RESOURCES_DIR, safe_name),
            os.path.join(RESOURCES_DIR, safe_name.capitalize()),
        ]
        for path in candidates:
            if os.path.isfile(path):
                mime = "video/mp4" if path.lower().endswith(".mp4") else (mimetypes.guess_type(path)[0] or "application/octet-stream")
                resp = send_file(path, mimetype=mime, conditional=True)
                resp.headers["Accept-Ranges"] = "bytes"
                resp.headers["Cache-Control"] = "public, max-age=86400"
                return resp
        return jsonify({"error": f"Media not found: {safe_name}"}), 404

    @app.route("/mito-lan.crt", methods=["GET"])
    def download_cert():
        cert_path = os.path.join(CERTS_DIR, "mito-lan.crt")
        if not os.path.isfile(cert_path):
            ensure_lan_tls_cert()
        if os.path.isfile(cert_path):
            return send_file(
                cert_path,
                mimetype="application/x-x509-ca-cert",
                as_attachment=True,
                download_name="MITO-Local-CA.crt",
            )
        return jsonify({"error": "Certificate unavailable"}), 404

    # iPhone PWA static files
    @app.route("/", methods=["GET"])
    def serve_index():
        index_path = os.path.join(IPHONE_APP_DIR, "index.html")
        if os.path.isfile(index_path):
            return send_file(index_path)
        return jsonify({"ok": True, "message": "MITO Server Running (iPhoneApp/index.html not found yet)"})

    @app.route("/<path:filename>", methods=["GET"])
    def serve_pwa_file(filename: str):
        full = os.path.join(IPHONE_APP_DIR, filename)
        if os.path.isfile(full):
            return send_from_directory(IPHONE_APP_DIR, filename)
        index_path = os.path.join(IPHONE_APP_DIR, "index.html")
        if os.path.isfile(index_path):
            return send_file(index_path)
        return ("Not found", 404)

    return app


def _run_http_server(app: Flask) -> None:
    try:
        app.run(host=WS_HOST, port=HTTP_PORT, threaded=True, use_reloader=False)
    except OSError as e:
        print(f"[MITO HTTP] Port {HTTP_PORT} error: {e}")


def _run_https_server(app: Flask, ssl_context: tuple[str, str]) -> None:
    try:
        app.run(host=WS_HOST, port=HTTPS_PORT, threaded=True, use_reloader=False, ssl_context=ssl_context)
    except OSError as e:
        print(f"[MITO HTTPS] Port {HTTPS_PORT} error: {e}")


def start_bridge_server_thread(enable_https: bool = True) -> dict:
    """Start WebSocket + HTTP (+ optional HTTPS) servers once in background daemon threads."""
    global _SERVER_STARTED
    with _START_LOCK:
        if _SERVER_STARTED:
            return {"lan_ip": get_lan_ip(), "http_port": HTTP_PORT, "https_port": HTTPS_PORT, "ws_port": WS_PORT}
        _SERVER_STARTED = True

    lan_ip = get_lan_ip()
    ssl_ctx = None
    if enable_https and os.environ.get("MITO_DISABLE_HTTPS") != "1":
        ssl_ctx = ensure_lan_tls_cert()

    ws_thread = threading.Thread(target=_run_ws_server, args=(ssl_ctx,), daemon=True, name="MITO-WS")
    ws_thread.start()

    app = create_flask_app()
    http_thread = threading.Thread(target=_run_http_server, args=(app,), daemon=True, name="MITO-HTTP")
    http_thread.start()

    https_enabled = False
    if ssl_ctx:
        https_thread = threading.Thread(target=_run_https_server, args=(app, ssl_ctx), daemon=True, name="MITO-HTTPS")
        https_thread.start()
        https_enabled = True

    print("=" * 60)
    print("  MITO Companion Server Ready")
    print(f"  Local WebSocket : ws://127.0.0.1:{WS_PORT}")
    print(f"  iPhone App HTTP : http://{lan_ip}:{HTTP_PORT}")
    if https_enabled:
        print(f"  iPhone Mic HTTPS: https://{lan_ip}:{HTTPS_PORT}")
        print(f"  Cert Download   : http://{lan_ip}:{HTTP_PORT}/mito-lan.crt")
    print("=" * 60)

    return {
        "lan_ip": lan_ip,
        "http_port": HTTP_PORT,
        "https_port": HTTPS_PORT if https_enabled else None,
        "ws_port": WS_PORT,
    }


if __name__ == "__main__":
    start_bridge_server_thread(enable_https=True)
    while True:
        time.sleep(1)
