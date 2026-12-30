
# Replace AppOpener with macOS open command
from typing import Any
from webbrowser import open as webopen
search: Any
playonyt: Any
try:
    from pywhatkit import search, playonyt  # type: ignore
except Exception as e:
    print(f"[MITO] pywhatkit unavailable: {e}")
    search = None
    playonyt = None
from dotenv import dotenv_values
from bs4 import BeautifulSoup, Tag
from rich import print
from groq import Groq  # type: ignore
import webbrowser
import subprocess 
import requests
keyboard: Any
try:
    import keyboard  # type: ignore
except ImportError:
    keyboard = None
import asyncio
import os

env_vars = dotenv_values(".env")
GroqAPIKey = env_vars.get("GroqAPIKey")

classes = ["zCubwf","hgKElc","LTKOD sY7ric","Z0LcW","gsrt vk_bk FzvWSb YwPhnf","pclqee","tw-Data-text tw-text-small tw-ta",
           "IZ6rdc","O5uR6d LTKOO","vlzY6d","webanswers-webanswers_table__webanswers-table","dDoNo ikb4Bb gsrt","sXLaOe",
           "LWkfKe","VQF4g","qv3Wpe","kno-rdesc","SPZz6b"]

useragent = 'Mozilla/5.0 (Windows NT 10.0;Win64;x64)AppleWebKit/537.36(KHTML,like Gecko)Chrome/100.0.4896.75 Safari/537.36'

client = Groq(api_key=GroqAPIKey) if GroqAPIKey else None

professional_responses = [
    "Your satisfaction is my top priority; feel free to reach out if there's anything else I can help you with.",
    "I'm at your service for any additional questions or support you any need-don't hesitate to ask.",
    ]

messages: list[Any] = []

SystemChatBot: list[Any] = [{"role": "system", "content": f"Hello, I am {os.environ.get('USER', 'User')}, You're a content writer. You have to write content like letter."}]


def GoogleSearch(Topic):
    if search is None:
        print("[MITO] Google Search unavailable.")
        return False
    search(Topic)
    return True


def  Content(Topic):
    def OpenNotes(File):
        # Use macOS's default text editor (TextEdit)
        subprocess.Popen(["open", "-a", "Notes", File])

    def ContentWriterAI(prompt):
        if client is None:
            return "Groq API key is missing."
        messages.append({"role": "user", "content":f"{prompt}"})

        candidate_models = ["groq/compound", "groq/compound-mini", "qwen/qwen3.6-27b"]
        completion: Any = None
        for model in candidate_models:
            try:
                completion = client.chat.completions.create(
                    model=model,
                    messages= SystemChatBot + messages,  
                    max_tokens=2048,
                    temperature=0.7,
                    top_p=1,
                    stream=True,
                    stop=None
                )
                break
            except Exception as e:
                print(f"[MITO ContentWriterAI Warning] Model {model} failed: {e}")
                continue

        if completion is None:
            return "Failed to generate content."

        Answer = ""

        for chunk in completion:
            if chunk.choices[0].delta.content:
                Answer += chunk.choices[0].delta.content

        Answer = Answer.replace("</s>","")
        messages.append({"role": "assistant", "content": Answer})
        return Answer
    
    topic_name = str(Topic).replace("Content ", "")
    ContentByAI = ContentWriterAI(topic_name)

    os.makedirs("Data", exist_ok=True)
    safe_topic = "".join(c for c in topic_name.lower().replace(' ', '') if c.isalnum() or c in ('-', '_')) or "note"
    content_path = os.path.join("Data", f"{safe_topic}.txt")
    with open(content_path, "w", encoding="utf-8") as file:
        file.write(ContentByAI)
    
    OpenNotes(content_path)
    return True



def YouTubeSearch(Topic):
    Url4Search = f"https://www.youtube.com/results?search_query={Topic}"
    webbrowser.open(Url4Search)
    return True



def PlayYoutube(query):
    if playonyt is None:
        print("[MITO] YouTube playback unavailable.")
        return False
    playonyt(query)
    return True



APP_ALIASES: dict[str, str] = {
    "whatsapp": "WhatsApp",
    "whats app": "WhatsApp",
    "chrome": "Google Chrome",
    "google chrome": "Google Chrome",
    "safari": "Safari",
    "notes": "Notes",
    "apple notes": "Notes",
    "music": "Music",
    "apple music": "Music",
    "spotify": "Spotify",
    "vscode": "Visual Studio Code",
    "vs code": "Visual Studio Code",
    "visual studio code": "Visual Studio Code",
    "code": "Visual Studio Code",
    "telegram": "Telegram",
    "discord": "Discord",
    "finder": "Finder",
    "settings": "System Settings",
    "system settings": "System Settings",
    "terminal": "Terminal",
    "calendar": "Calendar",
    "calculator": "Calculator",
    "photos": "Photos",
    "facetime": "FaceTime",
    "messages": "Messages",
    "mail": "Mail",
    "zoom": "zoom.us",
    "slack": "Slack",
}

WEB_FALLBACKS: dict[str, str] = {
    "whatsapp": "https://web.whatsapp.com",
    "whats app": "https://web.whatsapp.com",
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "twitter": "https://x.com",
    "x": "https://x.com",
    "gmail": "https://mail.google.com",
    "chatgpt": "https://chatgpt.com",
    "github": "https://github.com",
    "netflix": "https://www.netflix.com",
    "reddit": "https://www.reddit.com",
    "linkedin": "https://www.linkedin.com",
}


def resolve_app_name(app: str) -> str:
    clean = " ".join((app or "").strip().split())
    return APP_ALIASES.get(clean.lower(), clean)


def OpenApp(app, sess=None) -> bool:
    clean = " ".join((app or "").strip().strip(".,!?").split())
    if not clean:
        return False
    key = clean.lower()
    resolved = resolve_app_name(clean)

    # 1. Always try native macOS app FIRST (check returncode — open -a does not raise!)
    try:
        res = subprocess.run(["open", "-a", resolved], capture_output=True, text=True, timeout=6)
        if res.returncode == 0:
            return True
    except Exception as e:
        print(f"[SUMI OpenApp] Native launch error for {resolved}: {e}")

    # 2. Known web fallback (e.g. YouTube, Instagram, or WhatsApp Web if native missing)
    if key in WEB_FALLBACKS:
        try:
            webopen(WEB_FALLBACKS[key])
            return True
        except Exception:
            pass

    # 3. Direct domain-like target (e.g. "open github.com")
    if "." in clean and " " not in clean:
        url = clean if clean.startswith(("http://", "https://")) else f"https://{clean}"
        try:
            webopen(url)
            return True
        except Exception:
            pass

    # 4. Last-resort Google result fallback
    try:
        client_sess = sess if sess is not None else requests.session()
        response = client_sess.get(
            f"https://www.google.com/search?q={clean}",
            headers={"User-Agent": useragent},
            timeout=5,
        )
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            links = soup.find_all('a', {'jsname': 'UWckNb'})
            hrefs = [link.get('href') for link in links if isinstance(link, Tag)]
            if hrefs and isinstance(hrefs[0], str):
                webopen(hrefs[0])
                return True
    except Exception:
        pass
    return False


def CloseApp(app) -> bool:
    clean = " ".join((app or "").strip().strip(".,!?").split())
    if not clean:
        return False
    resolved = resolve_app_name(clean)
    try:
        cmd = f'tell application "{resolved}" to quit'
        result = subprocess.run(["osascript", "-e", cmd], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            return True
        pk = subprocess.run(["pkill", "-if", resolved], capture_output=True, timeout=4)
        return pk.returncode == 0
    except Exception:
        return False


def System(command) -> bool:
    cmd = (command or "").strip().lower()
    # Use native macOS AppleScript first (works reliably without root/accessibility!)
    try:
        if cmd == "mute":
            res = subprocess.run(["osascript", "-e", "set volume with output muted"], capture_output=True, timeout=4)
            return res.returncode == 0
        if cmd == "unmute":
            res = subprocess.run(["osascript", "-e", "set volume without output muted"], capture_output=True, timeout=4)
            return res.returncode == 0
        if cmd in ("volume_up", "volume up"):
            res = subprocess.run(
                ["osascript", "-e", "set volume output volume ((output volume of (get volume settings)) + 10)"],
                capture_output=True,
                timeout=4,
            )
            return res.returncode == 0
        if cmd in ("volume_down", "volume down"):
            res = subprocess.run(
                ["osascript", "-e", "set volume output volume ((output volume of (get volume settings)) - 10)"],
                capture_output=True,
                timeout=4,
            )
            return res.returncode == 0
    except Exception as e:
        print(f"[SUMI System] AppleScript error: {e}")

    if keyboard is None:
        return False
    if cmd == "mute":
        keyboard.press_and_release("volume mute")
    elif cmd == "unmute":
        keyboard.press_and_release("volume unmute")
    elif cmd in ("volume_up", "volume up"):
        keyboard.press_and_release("volume up")
    elif cmd in ("volume_down", "volume down"):
        keyboard.press_and_release("volume down")
    else:
        return False
    return True

async def TranslateAndExecute(commands: list[str]):
    funcs = []

    for command in commands:
        if command.startswith("open "):
            if "open it" in  command:
                pass
            if "open file" == command:
                pass
            else:
                fun = asyncio.to_thread(OpenApp,command.removeprefix("open "))
                funcs.append(fun)
        
        elif command.startswith("general "):
            pass
        elif command.startswith("realtime "):
            pass
        elif command.startswith("close "):
            fun = asyncio.to_thread(CloseApp,command.removeprefix("close "))
            funcs.append(fun)
             
        elif command.startswith("play "):
            fun = asyncio.to_thread(PlayYoutube, command.removeprefix("play "))
            funcs.append(fun)

        elif command.startswith("content "):
            fun = asyncio.to_thread(Content, command.removeprefix("content "))
            funcs.append(fun)
        
        elif command.startswith("google search "):
            fun = asyncio.to_thread(GoogleSearch, command.removeprefix("google search "))
            funcs.append(fun)
        
        elif command.startswith("youtube search "):
            fun = asyncio.to_thread(YouTubeSearch, command.removeprefix("youtube search "))
            funcs.append(fun)

        elif command.startswith("system "):
            fun = asyncio.to_thread(System, command.removeprefix("system "))
            funcs.append(fun)

        else:
            print(f"No Function Found for {command}")

    if not funcs:
        return

    results = await asyncio.gather(*funcs, return_exceptions=True)

    for result in results:
        if isinstance(result, Exception):
            yield False
        else:
            yield result


async def Automation(commands: list[str]) -> bool:
    """Execute commands and return True ONLY if every command actually succeeded."""
    outcomes: list[bool] = []
    async for result in TranslateAndExecute(commands):
        outcomes.append(bool(result))
    if not outcomes:
        return False
    return all(outcomes)
