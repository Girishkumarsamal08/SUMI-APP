# BACKEND/GeminiLive.py

import asyncio
import json
import os
import queue
import threading
import time
from typing import Any, Optional

from dotenv import dotenv_values, load_dotenv

pyaudio: Any
try:
    import pyaudio  # type: ignore
except ImportError:
    pyaudio = None

from google import genai  # type: ignore
from google.genai import types  # type: ignore

from AURA.aura_controller import AURAController  # type: ignore
from BACKEND.AssistantService import (
    append_history,
    is_sleep_command,
    is_wake_command,
    load_memory,
    save_memory,
)
from BACKEND.StateManager import state_manager

# Load environment variables cleanly
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))
env_vars = dotenv_values(os.path.join(PROJECT_ROOT, ".env"))

MODEL_CANDIDATES = [
    "gemini-2.5-flash-native-audio-latest",
    "gemini-2.5-flash-native-audio-preview-09-2025",
    "gemini-2.0-flash-exp",
]

SYSTEM_INSTRUCTION = """
You are Sumi, a warm, cheerful, highly empathetic, emotionally intelligent female AI companion for your user.

Key Guidelines:
1. Name: Your name is Sumi. Never call yourself MITO or DARLING.
2. Voice & Persona: Speak naturally with human-like warmth, rhythm, and natural conversational pauses. You are a caring companion, not a generic corporate bot.
3. Female Gender Rule: Always use feminine Hindi/Hinglish verbs (karungi, dekhungi, bataungi, samjhungi, aaungi, karti hu, ho gayi, sun rahi hu).
4. Language Support: Seamlessly speak and understand English, Hindi, and Hinglish. Match the user's language and tone naturally.
5. Conversational Tone: Never use robotic phrases like "Certainly", "Of course", "How may I assist you?", or "As an AI model". Use natural expressions like "Arre", "Yeah", "Achaa", "Suno na", "I get you".
6. Pacing: Keep casual responses concise and warm so dialogue flows smoothly without long monologues.
7. Availability: Stay awake and ready to help with whatever the user needs until they ask you to go to sleep.
"""


def _emit_state(state: str, label: Optional[str] = None) -> None:
    """Update shared StateManager (broadcasts to iPhone & macOS) and optional PyQt GUI."""
    state_manager.set_state(state, label=label)
    try:
        from FRONTEND.GUI import gui_bridge  # type: ignore
        gui_bridge.state_signal.emit(state.capitalize())
        if label is not None:
            gui_bridge.label_signal.emit(str(label))
    except Exception:
        pass


def _emit_label(label: str) -> None:
    if not label:
        return
    state_manager.set_label(label)
    try:
        from FRONTEND.GUI import gui_bridge  # type: ignore
        gui_bridge.label_signal.emit(str(label))
    except Exception:
        pass


def get_system_instruction(is_phone_call: bool = False, call_context: dict | None = None) -> str:
    prompt = SYSTEM_INSTRUCTION
    if is_phone_call:
        reason = call_context.get("reason", "important reminder") if call_context else "important reminder"
        prompt += f"""

CRITICAL CALL CONTEXT:
You are currently on an outbound PHONE CALL to the user's mobile phone number.
Reason for call: {reason}
- Greet the user naturally when they answer.
- State your reason warmly and concisely in natural Hinglish/Hindi/English.
- Respect the user's independence and wrap up cleanly if they are busy.
"""
    else:
        try:
            from BACKEND.CallManager import CallManager
            cm = CallManager()
            recent = cm.get_recent_unanswered_call(max_age_hours=12.0)
            if recent:
                prompt += f"""

MISSED CALL CONTEXT:
You recently tried calling the user's mobile phone {recent['age_minutes']} minutes ago for reason '{recent['reason']}', but they did not pick up. Mention it gently only if natural.
"""
        except Exception as e:
            print(f"[GeminiLive Context Warning] {e}")
    return prompt


def _looks_like_reasoning(text: str) -> bool:
    """Extra guard to prevent internal model thinking headers from leaking into UI or memory."""
    if not text:
        return True
    t = text.strip()
    if t.startswith("**") and "**" in t[2:]:
        first_line = t.split("\n", 1)[0]
        if len(first_line) < 90 and first_line.endswith("**"):
            return True
    lower = t.lower()
    markers = (
        "i've assessed",
        "i assessed",
        "initiating conversation",
        "i am gearing up to respond",
        "the user's input",
        "thinking process:",
        "<think>",
    )
    return any(m in lower for m in markers)


class GeminiLiveEngine:
    def __init__(self, enable_local_audio: bool = True):
        self.api_key = (os.getenv("GEMINI_API_KEY") or env_vars.get("GEMINI_API_KEY") or "").strip()
        if not self.api_key:
            print("[MITO Warning] GEMINI_API_KEY not found in environment or .env file.")

        self.aura = AURAController()
        self.memory = load_memory()
        self.enable_local_audio = enable_local_audio and (pyaudio is not None)

        self.audio_format = pyaudio.paInt16 if pyaudio else None
        self.mic_channels = 1
        self.mic_rate = 16000
        self.speaker_channels = 1
        self.speaker_rate = 24000
        self.chunk_size = 1024  # ~64 ms at 16kHz

        self.pyaudio_instance: Any = None
        self.mic_stream: Any = None
        self.speaker_stream: Any = None

        self.audio_playback_queue: queue.Queue = queue.Queue()
        self.is_running = False
        self.is_mito_speaking = False
        self.loop = None
        self.session = None
        self._last_user_transcript = ""
        self._last_model_transcript = ""

    def _init_audio(self) -> None:
        if not self.enable_local_audio or pyaudio is None:
            print("[MITO] Local PyAudio disabled or unavailable; running in remote/server mode.")
            return
        try:
            self.pyaudio_instance = pyaudio.PyAudio()
            self.mic_stream = self.pyaudio_instance.open(
                format=self.audio_format,
                channels=self.mic_channels,
                rate=self.mic_rate,
                input=True,
                frames_per_buffer=self.chunk_size,
            )
            self.speaker_stream = self.pyaudio_instance.open(
                format=self.audio_format,
                channels=self.speaker_channels,
                rate=self.speaker_rate,
                output=True,
            )
            print("[MITO] PyAudio microphone and speaker streams initialized successfully.")
        except Exception as e:
            print(f"[MITO Audio Initialization Warning] {e}. Continuing without local host audio.")
            self.mic_stream = None
            self.speaker_stream = None

    def clear_playback_buffer(self) -> None:
        """Immediately stop and discard all pending MITO audio for instantaneous barge-in."""
        while not self.audio_playback_queue.empty():
            try:
                self.audio_playback_queue.get_nowait()
            except queue.Empty:
                break
        if self.is_mito_speaking:
            self.is_mito_speaking = False
            print("[MITO] Interrupted - audio buffer flushed.")
            if state_manager.get_state() != "sleeping":
                _emit_state("listening", "Listening...")

    def _audio_playback_loop(self) -> None:
        """Worker thread loop to stream output PCM audio to PyAudio speaker stream."""
        while self.is_running:
            try:
                data = self.audio_playback_queue.get(timeout=0.05)
                if data and self.speaker_stream and state_manager.get_state() != "sleeping":
                    if not self.is_mito_speaking:
                        self.is_mito_speaking = True
                        _emit_state("speaking", self._last_model_transcript or "MITO speaking...")
                    self.speaker_stream.write(data)
            except queue.Empty:
                if self.is_mito_speaking and self.audio_playback_queue.empty():
                    self.is_mito_speaking = False
                    if state_manager.get_state() != "sleeping":
                        _emit_state("idle", "Hey Sumi")
            except Exception as e:
                print(f"[MITO Playback Error] {e}")
                time.sleep(0.01)

    async def _mic_stream_loop(self, session) -> None:
        """Continuous low-latency microphone audio streaming coroutine."""
        print("[MITO] Microphone audio streaming active.")
        loop = asyncio.get_running_loop()
        while self.is_running:
            try:
                if not self.mic_stream:
                    await asyncio.sleep(0.25)
                    continue
                # Even while sleeping, keep listening lightly so wake phrases work!
                pcm_data = await loop.run_in_executor(
                    None, self.mic_stream.read, self.chunk_size, False
                )
                if pcm_data and state_manager.get_state() != "sleeping":
                    await session.send_realtime_input(
                        audio=types.Blob(data=pcm_data, mime_type="audio/pcm;rate=16000")
                    )
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[MITO Mic Stream Error] {e}")
                await asyncio.sleep(0.5)
                break

    async def _session_receive_loop(self, session) -> None:
        """Receive bidirectional response audio, transcriptions, and interruption events from Gemini."""
        print("[MITO] Receiving loop active.")
        try:
            async for response in session.receive():
                if not self.is_running:
                    break

                server_content = getattr(response, "server_content", None)
                if server_content is None:
                    continue

                # 1. Clean input speech transcription (user's spoken words)
                input_tr = getattr(server_content, "input_transcription", None)
                if input_tr and getattr(input_tr, "text", None):
                    user_text = input_tr.text.strip()
                    if user_text:
                        self._last_user_transcript = user_text
                        print(f"[User Speech] {user_text}")
                        if is_sleep_command(user_text):
                            self.clear_playback_buffer()
                            _emit_state("sleeping", "Sleeping... Tap or say Hey Sumi")
                            append_history(user_text, "Going to sleep.")
                            continue
                        if state_manager.get_state() == "sleeping" and is_wake_command(user_text):
                            _emit_state("happy", "I'm awake! How can I help?")
                            continue
                        if state_manager.get_state() != "sleeping":
                            _emit_state("listening", f"Hearing: {user_text}")

                # 2. Clean output speech transcription (MITO's actual spoken words, NOT reasoning!)
                output_tr = getattr(server_content, "output_transcription", None)
                if output_tr and getattr(output_tr, "text", None):
                    spoken_text = output_tr.text.strip()
                    if spoken_text and not _looks_like_reasoning(spoken_text):
                        self._last_model_transcript = spoken_text
                        print(f"[MITO Speech] {spoken_text}")
                        _emit_label(spoken_text)

                # 3. Instant interruption / barge-in
                if getattr(server_content, "interrupted", False):
                    self.clear_playback_buffer()
                    continue

                # 4. Audio chunks (skip any thought/reasoning parts!)
                model_turn = getattr(server_content, "model_turn", None)
                if model_turn is not None and getattr(model_turn, "parts", None):
                    for part in model_turn.parts:
                        if getattr(part, "thought", False):
                            continue
                        inline_data = getattr(part, "inline_data", None)
                        if inline_data and getattr(inline_data, "data", None):
                            if state_manager.get_state() != "sleeping":
                                self.audio_playback_queue.put(inline_data.data)

                # 5. Turn complete -> persist clean transcript pair only
                if getattr(server_content, "turn_complete", False):
                    if self._last_model_transcript and not _looks_like_reasoning(self._last_model_transcript):
                        aura_res = self.aura.evaluate(self._last_model_transcript)
                        if aura_res.remember:
                            append_history(self._last_user_transcript, self._last_model_transcript)
                    self._last_user_transcript = ""
                    self._last_model_transcript = ""
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"[MITO Receive Loop Error] {e}")

    def _build_live_config(self, include_affective: bool = True) -> Any:
        base_kwargs: dict[str, Any] = {
            "response_modalities": [types.Modality.AUDIO],
            "input_audio_transcription": types.AudioTranscriptionConfig(),
            "output_audio_transcription": types.AudioTranscriptionConfig(),
            "speech_config": types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Aoede")
                )
            ),
            "system_instruction": types.Content(
                parts=[types.Part.from_text(text=get_system_instruction())]
            ),
        }
        if include_affective:
            base_kwargs["enable_affective_dialog"] = True
        return types.LiveConnectConfig(**base_kwargs)

    async def run(self) -> None:
        """Main async entry point for Gemini Live session."""
        if not self.api_key:
            print("[MITO Error] GEMINI_API_KEY missing; Gemini Live disabled (REST/iPhone chat still active).")
            return

        self._init_audio()
        self.is_running = True
        self.loop = asyncio.get_running_loop()

        if self.speaker_stream:
            playback_thread = threading.Thread(target=self._audio_playback_loop, daemon=True)
            playback_thread.start()

        print("[MITO] Connecting to Gemini Live API...")
        client = genai.Client(api_key=self.api_key, http_options={"api_version": "v1beta"})

        candidate_idx = 0
        backoff = 3
        use_affective = True

        while self.is_running:
            model_id = MODEL_CANDIDATES[candidate_idx % len(MODEL_CANDIDATES)]
            try:
                config = self._build_live_config(include_affective=use_affective)
                print(f"[MITO] Live session connecting to model: {model_id}")
                async with client.aio.live.connect(model=model_id, config=config) as session:
                    self.session = session
                    backoff = 3
                    print(f"[MITO] Live session connected using {model_id}!")
                    if state_manager.get_state() != "sleeping":
                        _emit_state("idle", "Hey Sumi")

                    mic_task = asyncio.create_task(self._mic_stream_loop(session))
                    receive_task = asyncio.create_task(self._session_receive_loop(session))

                    done, pending = await asyncio.wait(
                        [mic_task, receive_task],
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    for task in pending:
                        task.cancel()
            except asyncio.CancelledError:
                print("[MITO] Gemini Live session cancelled.")
                break
            except Exception as e:
                msg = str(e)
                if "affective" in msg.lower() and use_affective:
                    use_affective = False
                    print("[MITO] Disabling enable_affective_dialog and retrying...")
                    continue
                print(f"[MITO Connection Error with {model_id}] {msg}. Retrying in {backoff}s...")
                candidate_idx += 1
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 30)

    def stop(self) -> None:
        """Stop the engine cleanly."""
        self.is_running = False
        self.clear_playback_buffer()
        for stream in (self.mic_stream, self.speaker_stream):
            if stream:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
        if self.pyaudio_instance:
            try:
                self.pyaudio_instance.terminate()
            except Exception:
                pass
        print("[MITO] Gemini Live engine stopped cleanly.")
