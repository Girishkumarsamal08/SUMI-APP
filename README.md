# SUMI — Living 3D Personal AI Companion

**SUMI** is a warm, expressive, living 3D personal AI companion designed for **macOS** and **iPhone**. Instead of acting like a plain command-line chatbot, Sumi lives directly on your screen as a transparent floating 3D figure — roaming around your desktop, waving hello, laughing, sitting on a cozy chair, curling up in bed to sleep, listening and speaking with real emotion in her voice, seeing your screen, remembering your life, and keeping you company until you ask her to sleep.

---

## ✨ What SUMI Does

- **Living 3D Desktop Toy (`Sumi.app` on macOS)**
  - Transparent borderless floating character with **no white background**.
  - **Autonomous roaming**: strolls across the desktop with left/right walk cycles, pauses to smile, laugh, think, or playfully turn around.
  - **Isolated arm-only wave**: head, hair, torso, and legs stay steady while her forearm waves hello.
  - **Cozy rising chair**: sits down on a pastel-pink & cream armchair when relaxing or told `"sit down"` / `"sit on Finder"`.
  - **Real-life bed sleeping**: brings out her cozy pillow-and-gingham bed with gentle breathing animation and floating `z Z Z` when quiet or told `"go to sleep"` / `"so jao"`.
  - **Direct interaction**: click to wave, double-click to laugh, drag anywhere on screen, or control from the **Sumi** menu bar icon.
- **Voice Listening & Emotion-Modulated Speaking (`SumiVoiceEngine.swift`)**
  - Native macOS `AVAudioEngine` + `SFSpeechRecognizer` with echo suppression (pauses mic while speaking so she finishes 100% of every response cleanly without cutting herself off).
  - Speaks via `/api/tts` (ElevenLabs / `edge-tts` / macOS `Lekha` & `Samantha`) with instant `AVSpeechSynthesizer` fallback.
  - Modulates **voice rate, pitch, and expression** by emotion (`excited`, `happy`, `laughing`, `playful`, `loving`, `caring`, `tired`, `stressed`, `sad`, `frustrated`, `confused`, `bored`, `assistant`, `sleepy`).
- **Human-Like Personality & Multi-Turn Companion Brain**
  - **3 automatic communication modes**: `casual` (loving & playful), `caring` (gentle & supportive), `assistant` (sharp & task-focused).
  - **Cute pet-name rotation & anti-repetition**: knows her owner privately while addressing them naturally with varied affectionate nicknames (`honey`, `darling`, `love`, `sweetheart`, `jaan`, `cutie`, etc.).
  - **One-by-one conversation state machine**: `IDLE → LISTENING → PROCESSING → RESPONDING → WAITING_FOR_USER → FOLLOW_UP → COMPLETED` with duplicate-ASR protection and multi-turn slot filling.
  - **Location awareness & departure/arrival flows**: understands colleges (e.g. KIIT), malls (e.g. Esplanade Mall), markets, airports, hospitals, cafes, and unfamiliar places (asks curiously and remembers them — never invents facts).
  - **Structured personal memory**: long-term facts, preferences, routines/projects, familiar places, reminders with due times, shopping list, and quiet-hours-aware proactive check-ins.
- **Live Screen Awareness & Local Owner Recognition**
  - Knows your active frontmost app & window coordinates (`ScreenAwareness.py`) and analyzes live screenshots via Gemini/Groq Vision when you ask `"what am I doing?"`, `"look at my screen"`, or `"where is ..."`.
  - Privacy-first **on-demand local face recognition** (`OwnerRecognition.py`) stored only in `Data/owner_face.npz` (gitignored, never uploaded).
- **iPhone Companion (2 Options)**
  - **Instant iPhone Web App / PWA (`iPhoneApp/`)**: served over Wi-Fi (`http://<mac-ip>:8080` and `https://<mac-ip>:8443` with auto-generated LAN cert) with Screen Wake Lock so she stays awake on your iPhone screen until you tell her to sleep.
  - **Native iOS SwiftUI Project (`MITO-iOS/MITO.xcodeproj`)**: XcodeGen-ready project bundling Sumi's transparent sprites, `AVAudioEngine` + `SFSpeechRecognizer`, `isIdleTimerDisabled`, and Mac sync.

---

## 🗂️ Project Structure

```text
.
├── Main.py                         # Unified backend entry point (headless server / legacy GUI)
├── run_mito.sh                     # Starts backend for macOS Sumi.app (logs to /tmp/sumi_backend.log)
├── run_iphone.sh                   # Starts unified HTTP/HTTPS/WS server for iPhone PWA
├── build_app.sh                    # macOS app bundle build script
├── IPHONE_SETUP.md                 # Step-by-step iPhone PWA & native Xcode setup guide
│
├── BACKEND/
│   ├── AssistantService.py         # Core brain, routing, LLM fallback (Gemini/Groq), TTS, tools
│   ├── BridgeServer.py             # Dual HTTP (8080) + HTTPS (8443) + WS (8765/8766) server
│   ├── StateManager.py             # Thread-safe visual/awake state broadcaster
│   ├── personality_engine.py       # Modes, pet-name rotation, anti-repetition, emotion voice styles
│   ├── conversation_state_machine.py # Explicit turn state machine & duplicate ASR guard
│   ├── conversation_manager.py     # Multi-turn context & slot-filling pending flows
│   ├── emotional_context.py        # Nuanced emotion detection -> voice & expression hints
│   ├── location_intelligence.py    # Place categories, landmarks, optional Maps/OSM, place memory
│   ├── departure_handler.py        # Going out / leaving home conversations
│   ├── arrival_handler.py          # Return home conversations
│   ├── personal_memory.py          # Structured 5-layer persistent memory
│   ├── task_manager.py             # Due-time reminders, shopping list, quiet-hours nudges
│   ├── ScreenAwareness.py          # Active window coordinates + live screenshot vision
│   ├── OwnerRecognition.py         # Local opt-in OpenCV face enrollment & recognition
│   ├── GeminiLive.py               # Gemini Live native audio engine
│   └── Automation.py, Chatbot.py, Model.py, Memory.py, TextToSpeech.py, SpeechToText.py, VisionEngine.py
│
├── MITO-macOS/                     # Native macOS SwiftUI source for Sumi.app
│   └── Sources/
│       ├── MITOApp.swift           # App lifecycle, menu bar, auto-launch backend, permissions
│       ├── Core/
│       │   ├── MITOState.swift             # State & animation channels
│       │   ├── SumiMotionController.swift  # Desktop roaming, arm-only wave, chair & bed timers
│       │   ├── SumiVoiceEngine.swift       # Native mic, speech recognition, emotion-modulated TTS
│       │   └── MITORuntimeBridge.swift     # WebSocket state sync
│       ├── Views/
│       │   ├── CharacterView.swift         # Layered sprites, arm pivot, rising chair, cozy bed + Zzz
│       │   └── ContentView.swift           # Speech bubble, mic dot, tap/double-tap interactions
│       └── Window/
│           └── TransparentWindowController.swift
│
├── Sumi.app/                       # Built & ad-hoc signed macOS companion app (installed to /Applications)
├── iPhoneApp/                      # Installable iPhone PWA (HTML/CSS/JS, manifest, service worker, icons)
├── MITO-iOS/                       # XcodeGen-ready native iOS SwiftUI project (MITO.xcodeproj)
├── Resources/sumi/                 # Canonical 3D reference views, transparent PNG sprites & app icon
├── AURA/                           # Safety & guard modules (intent, emotion, identity, memory, voice)
├── FRONTEND/                       # Legacy PyQt5 overlay assets
├── WAKEWORD/                       # Wake word assets & script
├── HARDWARE/                       # ESP32 companion firmware & docs
└── mito-desk-companion-v1/         # Desk companion CAD (.kcl), firmware & diagnostics
```

---

## 🚀 Quick Start

### 1. Environment Variables (`.env`, not committed)
Create a `.env` file in the project root with the keys you want to enable:
```env
Assistantname = Sumi
GEMINI_API_KEY = your_gemini_key
GroqAPIKey = your_groq_key
CO_API_KEY = your_cohere_key          # optional
ELEVENLABS_API_KEY = your_el_key      # optional
GOOGLE_MAPS_API_KEY = your_maps_key   # optional for place lookups
```

### 2. Run on macOS
```bash
open /Applications/Sumi.app   # or open Sumi.app
```
On first open, Sumi enables **Mic Listening** & **Auto-Roam**, prompts for **Microphone**, **Speech Recognition**, **Camera** (opt-in), and **Screen Recording**, and greets you aloud.

### 3. Run on iPhone (Zero Xcode Required)
```bash
bash run_iphone.sh
```
Open the printed LAN URL on your iPhone in Safari (see [IPHONE_SETUP.md](IPHONE_SETUP.md) for HTTPS mic setup and **Add to Home Screen**).

---

## 🔒 Privacy & Security
- `.env`, local TLS private keys (`Data/certs/`), and face biometrics (`Data/owner_face.npz`) are strictly ignored by Git.
- Webcam access happens **only** when you explicitly ask Sumi to learn or recognize your face.
- Screen capture happens **only** when you ask a screen-related question or click **Look at My Screen**.
