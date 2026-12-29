# BACKEND/ScreenAwareness.py
"""
Live screen awareness for Sumi on macOS.
Knows which app/window you are using, lists visible open apps/windows,
and captures a live screenshot for multimodal Gemini/Groq Vision analysis.
"""

from __future__ import annotations

import base64
import os
import platform
import subprocess
import time
from typing import Any, Optional

SCREENSHOT_PATH = "/tmp/sumi_live_screen.jpg"


def get_frontmost_context() -> dict[str, str]:
    """Return active frontmost app and window title using AppleScript."""
    if platform.system() != "Darwin":
        return {"app": "", "window": "", "summary": ""}

    script = '''
    tell application "System Events"
        set frontApp to first application process whose frontmost is true
        set appName to name of frontApp
        set winTitle to ""
        try
            if (count of windows of frontApp) > 0 then
                set winTitle to name of front window of frontApp
            end if
        end try
        return appName & "|||" & winTitle
    end tell
    '''
    try:
        res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=3)
        if res.returncode == 0 and "|||" in res.stdout:
            app_name, win_title = res.stdout.strip().split("|||", 1)
            summary = f"{app_name} ({win_title})" if win_title.strip() else app_name
            return {"app": app_name.strip(), "window": win_title.strip(), "summary": summary}
    except Exception:
        pass
    return {"app": "", "window": "", "summary": ""}


def get_open_windows_summary(max_apps: int = 8) -> str:
    """List visible apps and their front windows/positions for spatial screen awareness."""
    if platform.system() != "Darwin":
        return ""
    script = '''
    tell application "System Events"
        set out to {}
        set procs to (every application process whose background only is false and visible is true)
        repeat with p in procs
            try
                set pName to name of p
                set wInfo to ""
                if (count of windows of p) > 0 then
                    set w to front window of p
                    set wName to name of w
                    try
                        set pos to position of w
                        set sz to size of w
                        set wInfo to " - " & wName & " [at " & (item 1 of pos) & "," & (item 2 of pos) & " size " & (item 1 of sz) & "x" & (item 2 of sz) & "]"
                    on error
                        set wInfo to " - " & wName
                    end try
                end if
                set end of out to pName & wInfo
            end try
        end repeat
        set AppleScript's text item delimiters to "\\n"
        return out as text
    end tell
    '''
    try:
        res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=4)
        if res.returncode == 0 and res.stdout.strip():
            lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()][:max_apps]
            return "\n".join(lines)
    except Exception:
        pass
    return ""


def capture_live_screen(max_width: int = 1280) -> Optional[str]:
    """Capture a compressed JPEG of the user's current screen."""
    if platform.system() != "Darwin":
        return None
    raw_png = "/tmp/sumi_live_screen.png"
    try:
        if os.path.exists(raw_png):
            os.remove(raw_png)
        res = subprocess.run(["screencapture", "-x", "-C", raw_png], capture_output=True, timeout=5)
        if res.returncode != 0 or not os.path.exists(raw_png) or os.path.getsize(raw_png) < 1000:
            # Fallback to PIL ImageGrab if screencapture CLI failed
            from PIL import ImageGrab  # type: ignore
            im = ImageGrab.grab()
            im.save(raw_png)
        if not os.path.exists(raw_png) or os.path.getsize(raw_png) < 1000:
            return None

        # Resize & compress to fast JPEG for low-latency multimodal vision
        from PIL import Image  # type: ignore
        with Image.open(raw_png) as im:
            im = im.convert("RGB")
            if im.width > max_width:
                ratio = max_width / float(im.width)
                im = im.resize((max_width, int(im.height * ratio)), Image.Resampling.LANCZOS)
            im.save(SCREENSHOT_PATH, "JPEG", quality=82)
        try:
            os.remove(raw_png)
        except OSError:
            pass
        return SCREENSHOT_PATH if os.path.exists(SCREENSHOT_PATH) else None
    except Exception as e:
        print(f"[Sumi Screen] Capture warning: {e}")
        return None


def find_window_target(app_query: str) -> Optional[dict[str, Any]]:
    """Find a visible macOS app window's screen rect so Sumi can walk over and sit on it."""
    if platform.system() != "Darwin":
        return None
    q = (app_query or "").strip().lower()
    if not q:
        return None
    safe_q = q.replace('"', "")
    script = f'''
    tell application "System Events"
        set procs to (every application process whose background only is false and visible is true)
        repeat with p in procs
            set pName to name of p
            if (pName as text) contains "{safe_q}" or (do shell script "echo " & quoted form of pName & " | tr '[:upper:]' '[:lower:]'") contains "{safe_q}" then
                if (count of windows of p) > 0 then
                    set w to front window of p
                    set pos to position of w
                    set sz to size of w
                    return pName & "|||" & (item 1 of pos) & "|||" & (item 2 of pos) & "|||" & (item 1 of sz) & "|||" & (item 2 of sz)
                end if
            end if
        end repeat
        return ""
    end tell
    '''
    try:
        res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=4)
        out = res.stdout.strip()
        if res.returncode == 0 and "|||" in out:
            parts = out.split("|||")
            if len(parts) == 5:
                return {
                    "app": parts[0],
                    "x": int(float(parts[1])),
                    "y": int(float(parts[2])),
                    "w": int(float(parts[3])),
                    "h": int(float(parts[4])),
                }
    except Exception:
        pass
    return None


def analyze_live_screen(user_question: str, owner_name: str, gemini_key: str = "", groq_key: str = "") -> str:
    """Inspect the user's live desktop (screenshot + open windows) and answer naturally as Sumi."""
    ctx = get_frontmost_context()
    windows = get_open_windows_summary()
    img_path = capture_live_screen()

    prompt = f"""You are Sumi, a warm, caring, smart female AI companion living on {owner_name}'s Mac desktop.
The user asked: "{user_question}"

ACTIVE WINDOW RIGHT NOW: {ctx.get('summary') or 'Unknown'}
OPEN WINDOWS & POSITIONS:
{windows or 'Unavailable'}

Look carefully at the screenshot of {owner_name}'s screen:
- Describe clearly what is on screen, what they are doing, and where key items/buttons/windows are located if they asked "where".
- Speak warmly in natural English/Hinglish matching their tone (use feminine Hindi verbs: dekh rahi hu, bataungi, karungi).
- Keep it concise and helpful (2 to 4 short spoken sentences), plain text only, NO emojis or markdown."""

    # 1. Gemini Vision (best quality for UI, code, errors, "where is what")
    if img_path and gemini_key:
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore

            with open(img_path, "rb") as f:
                img_bytes = f.read()
            client = genai.Client(api_key=gemini_key)
            for model_name in ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash", "gemini-2.5-flash-lite"]:
                try:
                    resp = client.models.generate_content(
                        model=model_name,
                        contents=[
                            types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                            prompt,
                        ],
                        config=types.GenerateContentConfig(temperature=0.5, max_output_tokens=320),
                    )
                    text = (getattr(resp, "text", "") or "").strip()
                    if text:
                        return text
                except Exception as inner_e:
                    print(f"[Sumi Vision] Gemini {model_name} failed: {inner_e}")
                    continue
        except Exception as e:
            print(f"[Sumi Vision] Gemini error: {e}")

    # 2. Groq Vision fallback
    if img_path and groq_key:
        try:
            from groq import Groq  # type: ignore
            with open(img_path, "rb") as f:
                encoded = base64.b64encode(f.read()).decode("utf-8")
            client = Groq(api_key=groq_key)
            msgs: list[Any] = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}},
                    ],
                }
            ]
            completion = client.chat.completions.create(
                model="meta-llama/llama-4-scout-17b-16e-instruct",
                messages=msgs,
                temperature=0.5,
                max_tokens=280,
            )
            text = (completion.choices[0].message.content or "").strip()
            if text:
                return text
        except Exception as e:
            print(f"[Sumi Vision] Groq fallback error: {e}")

    # 3. Metadata-only graceful fallback
    if ctx.get("summary"):
        return (
            f"Abhi aap {ctx['summary']} pe kaam kar rahe ho! "
            "Agar screenshot vision chahiye, toh Mac Settings > Privacy & Security > Screen Recording mein Sumi ya Terminal ko allow kar dena."
        )
    return "Main abhi aapki screen capture nahi kar paayi. Please Screen Recording permission enable kar dena System Settings mein!"
