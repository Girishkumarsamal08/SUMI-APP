(() => {
  "use strict";

  const STATE_TO_SPRITE = {
    sleeping: "sleep.png",
    waking: "wave.png",
    greeting: "wave.png",
    happy: "laugh.png",
    laughing: "laugh.png",
    idle: "front.png",
    walking: "walk_stride.png",
    listening: "listen.png",
    thinking: "think.png",
    speaking: "speak.png",
    sad: "think.png",
    error: "think.png",
  };

  const STATE_LABELS = {
    sleeping: "Sleeping",
    waking: "Waking up…",
    greeting: "Hello!",
    happy: "Smiling",
    laughing: "Haha!",
    idle: "Sumi is here",
    walking: "Walking…",
    listening: "Listening…",
    thinking: "Thinking…",
    speaking: "Speaking…",
    sad: "Hmm…",
    error: "Reconnecting…",
  };

  const SLEEP_PHRASES = [
    "go to sleep", "you can sleep", "sleep now", "sleep baby", "sleep sumi",
    "good night", "goodnight", "so jao", "soja", "sojao", "stop listening",
    "shut down", "shutdown", "turn off", "take rest", "go rest", "bye bye", "bye sumi",
  ];
  const WAKE_PHRASES = [
    "wake up", "hey sumi", "hi sumi", "hello sumi", "sumi wake", "sumi", "utho",
    "uth jao", "come back", "good morning sumi", "i need you",
  ];

  // DOM refs
  const body = document.body;
  const connDot = document.getElementById("connDot");
  const stateLabel = document.getElementById("stateLabel");
  const awakeText = document.getElementById("awakeText");
  const captionText = document.getElementById("captionText");
  const interimText = document.getElementById("interimText");
  const sumiSprite = document.getElementById("sumiSprite");
  const sleepOverlay = document.getElementById("sleepOverlay");
  const characterStage = document.getElementById("characterStage");
  const powerBtn = document.getElementById("powerBtn");
  const micBtn = document.getElementById("micBtn");
  const servicesBtn = document.getElementById("servicesBtn");
  const chatBtn = document.getElementById("chatBtn");
  const launchCurtain = document.getElementById("launchCurtain");
  const startBtn = document.getElementById("startBtn");
  const launchGreetingPreview = document.getElementById("launchGreetingPreview");
  const sheetBackdrop = document.getElementById("sheetBackdrop");
  const chatSheet = document.getElementById("chatSheet");
  const servicesSheet = document.getElementById("servicesSheet");
  const chatMessages = document.getElementById("chatMessages");
  const chatForm = document.getElementById("chatForm");
  const chatInput = document.getElementById("chatInput");
  const reminderForm = document.getElementById("reminderForm");
  const reminderInput = document.getElementById("reminderInput");
  const reminderList = document.getElementById("reminderList");
  const nicknameInput = document.getElementById("nicknameInput");
  const saveNicknameBtn = document.getElementById("saveNicknameBtn");
  const handsFreeToggle = document.getElementById("handsFreeToggle");
  const voiceReplyToggle = document.getElementById("voiceReplyToggle");
  const micSecurityNote = document.getElementById("micSecurityNote");
  const httpsLink = document.getElementById("httpsLink");
  const clearHistoryBtn = document.getElementById("clearHistoryBtn");
  const ttsAudio = document.getElementById("ttsAudio");

  // App state
  let currentState = "greeting";
  let isAwake = true;
  let hasStarted = false;
  let isSpeaking = false;
  let isBusy = false;
  let currentSpriteFile = "";
  let idleResetTimer = null;

  // WebSocket state
  let ws = null;
  let wsReconnectTimer = null;

  // Wake Lock state
  let wakeLock = null;
  let audioCtx = null;

  // Speech recognition state
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  let recognition = null;
  let micEnabled = true;
  let recActive = false;
  let recRestartTimer = null;

  // Build starry sky for sleep mode
  function buildStars() {
    const container = document.getElementById("sleepStars");
    if (!container) return;
    const frag = document.createDocumentFragment();
    for (let i = 0; i < 42; i++) {
      const s = document.createElement("span");
      s.className = "star";
      s.style.left = `${Math.random() * 100}%`;
      s.style.top = `${Math.random() * 75}%`;
      s.style.animationDelay = `${Math.random() * 4}s`;
      s.style.opacity = `${0.2 + Math.random() * 0.7}`;
      frag.appendChild(s);
    }
    container.appendChild(frag);
  }

  // Preload all Sumi transparent 3D poses so swaps are instant
  ["front.png", "side.png", "back.png", "wave.png", "laugh.png", "listen.png", "speak.png", "think.png", "walk_stride.png", "sleep.png"].forEach((f) => {
    const img = new Image();
    img.src = `/media/${f}`;
  });

  function switchVideo(fileName) {
    if (!fileName || currentSpriteFile === fileName || !sumiSprite) return;
    currentSpriteFile = fileName;
    sumiSprite.src = `/media/${fileName}`;
  }

  function setState(newState, labelText = null, scheduleIdleMs = 0) {
    const key = String(newState || "idle").toLowerCase();
    currentState = STATE_TO_SPRITE[key] ? key : "idle";
    isAwake = currentState !== "sleeping";
    body.setAttribute("data-state", currentState);

    stateLabel.textContent = STATE_LABELS[currentState] || currentState;
    awakeText.textContent = isAwake ? "Awake" : "Sleeping";
    switchVideo(STATE_TO_SPRITE[currentState]);

    if (labelText !== null && String(labelText).trim()) {
      captionText.textContent = String(labelText).trim();
    }

    clearTimeout(idleResetTimer);
    if (scheduleIdleMs > 0 && isAwake) {
      idleResetTimer = setTimeout(() => {
        if (isAwake && !isSpeaking && !isBusy) {
          setState(micEnabled && recActive ? "listening" : "idle");
        }
      }, scheduleIdleMs);
    }

    if (isAwake) {
      acquireWakeLock();
    } else {
      releaseWakeLock();
    }
  }

  function triggerEntrance() {
    characterStage.classList.remove("enter");
    void characterStage.offsetWidth;
    characterStage.classList.add("enter");
  }

  // Screen Wake Lock (keeps iPhone screen ON until user says sleep!)
  async function acquireWakeLock() {
    if (!isAwake || !hasStarted) return;
    if ("wakeLock" in navigator) {
      try {
        if (!wakeLock || wakeLock.released) {
          wakeLock = await navigator.wakeLock.request("screen");
          wakeLock.addEventListener("release", () => {
            if (isAwake && document.visibilityState === "visible") {
              acquireWakeLock();
            }
          });
        }
      } catch (e) {
        // Ignore gracefully on unsupported browsers
      }
    }
  }

  async function releaseWakeLock() {
    try {
      if (wakeLock && !wakeLock.released) {
        await wakeLock.release();
      }
    } catch (_) {}
    wakeLock = null;
  }

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && isAwake && hasStarted) {
      acquireWakeLock();
      if (micEnabled && handsFreeToggle.checked) {
        startRecognition();
      }
    }
  });

  // Audio unlock helper for iOS Safari
  function unlockAudio() {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC && !audioCtx) {
        audioCtx = new AC();
      }
      if (audioCtx && audioCtx.state === "suspended") {
        audioCtx.resume().catch(() => {});
      }
    } catch (_) {}
    // Prime <audio> element once
    ttsAudio.play().catch(() => {});
    ttsAudio.pause();
  }

  // Stop currently playing speech (barge-in!)
  function stopSpeech() {
    isSpeaking = false;
    try {
      ttsAudio.pause();
      ttsAudio.currentTime = 0;
    } catch (_) {}
    try {
      if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    } catch (_) {}
  }

  // Speak text using backend TTS -> iPhone Web Speech fallback
  async function speakText(text, afterState = "idle") {
    const clean = String(text || "").trim();
    if (!clean || !voiceReplyToggle.checked) {
      if (afterState === "sleeping") {
        setState("sleeping", "Sleeping… Tap or say Hey MITO");
      } else {
        setState(micEnabled && handsFreeToggle.checked ? "listening" : afterState, null, 2500);
      }
      return;
    }

    stopSpeech();
    isSpeaking = true;
    if (afterState !== "sleeping") {
      setState("speaking", clean);
    } else {
      captionText.textContent = clean;
      switchVideo("speak.png");
    }

    const finish = () => {
      isSpeaking = false;
      if (afterState === "sleeping") {
        setState("sleeping", "Sleeping… Tap or say Hey MITO");
      } else {
        setState("idle", clean);
        if (micEnabled && handsFreeToggle.checked && isAwake) {
          startRecognition();
        }
      }
    };

    try {
      const res = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: clean }),
      });
      if (res.ok && (res.headers.get("content-type") || "").includes("audio")) {
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        ttsAudio.src = url;
        ttsAudio.onended = () => {
          URL.revokeObjectURL(url);
          finish();
        };
        ttsAudio.onerror = () => {
          URL.revokeObjectURL(url);
          fallbackDeviceSpeak(clean, finish);
        };
        await ttsAudio.play();
        return;
      }
    } catch (_) {}

    fallbackDeviceSpeak(clean, finish);
  }

  function fallbackDeviceSpeak(text, onDone) {
    if (!("speechSynthesis" in window)) {
      setTimeout(onDone, 1200);
      return;
    }
    try {
      const utter = new SpeechSynthesisUtterance(text);
      const voices = window.speechSynthesis.getVoices() || [];
      const hasHindi = /[\u0900-\u097F]/.test(text) || /\b(main|aap|kaise|kya|nahi|yahin|bolo|gayi|hu)\b/i.test(text);
      const preferred = voices.find((v) =>
        hasHindi
          ? v.lang.startsWith("hi")
          : (v.lang.startsWith("en") && /samantha|ava|karen|moira|tessa|victoria|female/i.test(v.name))
      );
      if (preferred) utter.voice = preferred;
      utter.rate = 1.02;
      utter.pitch = 1.08;
      utter.onend = onDone;
      utter.onerror = onDone;
      window.speechSynthesis.speak(utter);
    } catch (_) {
      setTimeout(onDone, 1000);
    }
  }

  // Chat history UI
  function appendChatBubble(role, text) {
    const div = document.createElement("div");
    div.className = `msg ${role}`;
    div.textContent = text;
    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  function isLocalSleepPhrase(t) {
    const q = (t || "").toLowerCase().trim();
    if (!q) return false;
    if (["sleep", "goodnight", "good night", "bye", "so jao", "sojao"].includes(q)) return true;
    return SLEEP_PHRASES.some((p) => q.includes(p));
  }

  function isLocalWakePhrase(t) {
    const q = (t || "").toLowerCase().trim();
    if (!q) return false;
    if (["wake", "mito", "hey mito", "utho"].includes(q)) return true;
    return WAKE_PHRASES.some((p) => q.includes(p));
  }

  // Send message to backend
  async function sendMessage(text) {
    const clean = String(text || "").trim();
    if (!clean) return;

    stopSpeech();
    interimText.textContent = "";

    // If asleep, ignore unrelated background chatter
    if (!isAwake && !isLocalWakePhrase(clean)) {
      return;
    }

    appendChatBubble("user", clean);
    isBusy = true;

    if (isLocalSleepPhrase(clean)) {
      captionText.textContent = "Okay, going to sleep…";
    } else {
      setState("thinking", `“${clean}”`);
    }

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: clean, source: "iphone" }),
      });
      const data = await res.json();
      isBusy = false;

      if (!data || !data.reply) {
        if (data && data.state === "sleeping") {
          setState("sleeping");
        } else {
          setState("idle");
        }
        return;
      }

      appendChatBubble("mito", data.reply);

      if (data.action === "sleep" || data.state === "sleeping") {
        await speakText(data.reply, "sleeping");
      } else if (data.state === "happy") {
        triggerEntrance();
        setState("happy", data.reply);
        await speakText(data.reply, "idle");
      } else if (data.state === "sad") {
        setState("sad", data.reply);
        await speakText(data.reply, "idle");
      } else {
        await speakText(data.reply, "idle");
      }
      refreshReminders();
    } catch (e) {
      isBusy = false;
      const errMsg = "Connection lost for a second. Check that MITO is running on your Mac.";
      appendChatBubble("mito", errMsg);
      setState("error", errMsg, 4000);
    }
  }

  // Direct sleep / wake command
  async function sendCommand(action) {
    stopSpeech();
    if (action === "sleep") {
      try {
        const res = await fetch("/api/command", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action: "sleep" }),
        });
        const data = await res.json();
        const reply = data.reply || "Good night! Tap or say Hey MITO whenever you need me.";
        appendChatBubble("mito", reply);
        await speakText(reply, "sleeping");
      } catch (_) {
        setState("sleeping", "Sleeping… Tap or say Hey MITO");
      }
    } else if (action === "wake" || action === "greet") {
      triggerEntrance();
      try {
        const res = await fetch("/api/greeting?wake=1");
        const data = await res.json();
        const greeting = data.greeting || "Hey! I'm awake and right here for you.";
        appendChatBubble("mito", greeting);
        setState("happy", greeting);
        await speakText(greeting, "idle");
      } catch (_) {
        const fallback = "Hey! I'm awake and right here on your screen for you.";
        setState("happy", fallback);
        await speakText(fallback, "idle");
      }
    }
  }

  // Continuous Speech Recognition (stays alive while awake!)
  function setupRecognition() {
    if (!SpeechRec) return null;
    const rec = new SpeechRec();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = "en-IN"; // Understands English + Hinglish naturally!

    rec.onstart = () => {
      recActive = true;
      micBtn.classList.add("listening");
      micBtn.classList.remove("muted");
      if (isAwake && !isSpeaking && !isBusy) {
        setState("listening");
      }
    };

    rec.onresult = (event) => {
      let interim = "";
      let finalStr = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalStr += transcript;
        } else {
          interim += transcript;
        }
      }

      if (interim.trim()) {
        // Barge-in if user starts speaking while MITO talks
        if (isSpeaking && interim.trim().length > 3) {
          stopSpeech();
        }
        if (isAwake) {
          interimText.textContent = interim.trim();
        }
      }

      if (finalStr.trim()) {
        interimText.textContent = "";
        sendMessage(finalStr.trim());
      }
    };

    rec.onerror = (event) => {
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        micEnabled = false;
        micBtn.classList.add("muted");
        micBtn.classList.remove("listening");
        captionText.textContent = "Mic blocked — open HTTPS link in Services or use Chat.";
        return;
      }
    };

    rec.onend = () => {
      recActive = false;
      micBtn.classList.remove("listening");
      // Auto-restart continuous listening until user disables mic
      if (hasStarted && micEnabled && handsFreeToggle.checked) {
        clearTimeout(recRestartTimer);
        recRestartTimer = setTimeout(() => {
          if (!recActive && micEnabled && handsFreeToggle.checked) {
            try { rec.start(); } catch (_) {}
          }
        }, 350);
      }
    };

    return rec;
  }

  function startRecognition() {
    if (!SpeechRec) {
      micSecurityNote.textContent = "This browser does not expose SpeechRecognition. Use HTTPS or the Chat button, or build the native iOS app.";
      return;
    }
    if (!recognition) {
      recognition = setupRecognition();
    }
    if (recognition && !recActive) {
      try {
        recognition.start();
      } catch (_) {}
    }
  }

  function stopRecognition() {
    clearTimeout(recRestartTimer);
    if (recognition && recActive) {
      try { recognition.stop(); } catch (_) {}
    }
    recActive = false;
    micBtn.classList.remove("listening");
  }

  // WebSocket live sync with Mac backend
  function connectWS() {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      return;
    }
    const host = window.location.hostname || "127.0.0.1";
    const isSecure = window.location.protocol === "https:";
    const url = isSecure ? `wss://${host}:8766` : `ws://${host}:8765`;

    try {
      ws = new WebSocket(url);
      ws.onopen = () => {
        connDot.classList.remove("offline");
      };
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "state_update" && msg.state && !isSpeaking && !isBusy) {
            if (msg.state === "sleeping") {
              setState("sleeping", msg.label || "Sleeping… Tap or say Hey MITO");
            } else if (hasStarted) {
              setState(msg.state, msg.label || null);
            }
          } else if (msg.type === "text_update" && msg.text) {
            captionText.textContent = msg.text;
          }
        } catch (_) {}
      };
      ws.onerror = () => {
        connDot.classList.add("offline");
      };
      ws.onclose = () => {
        connDot.classList.add("offline");
        clearTimeout(wsReconnectTimer);
        wsReconnectTimer = setTimeout(connectWS, 3000);
      };
    } catch (_) {
      connDot.classList.add("offline");
    }
  }

  // Reminders CRUD
  async function refreshReminders() {
    try {
      const res = await fetch("/api/reminders");
      const data = await res.json();
      const items = data.reminders || [];
      reminderList.innerHTML = "";
      if (!items.length) {
        const empty = document.createElement("li");
        empty.className = "hint-text";
        empty.textContent = "No reminders yet. Tell MITO “remind me to …” or add one above.";
        reminderList.appendChild(empty);
        return;
      }
      for (const item of items) {
        const li = document.createElement("li");
        li.className = `reminder-item${item.done ? " done" : ""}`;
        const left = document.createElement("div");
        left.className = "rem-left";
        left.innerHTML = `<span>${item.done ? "✅" : "⭕"}</span><span class="rem-text"></span>`;
        left.querySelector(".rem-text").textContent = item.text;
        left.onclick = async () => {
          await fetch(`/api/reminders/${item.id}`, { method: "PATCH" });
          refreshReminders();
        };
        const del = document.createElement("button");
        del.className = "rem-del";
        del.textContent = "✕";
        del.onclick = async () => {
          await fetch(`/api/reminders/${item.id}`, { method: "DELETE" });
          refreshReminders();
        };
        li.append(left, del);
        reminderList.appendChild(li);
      }
    } catch (_) {}
  }

  async function loadMemoryAndNetwork() {
    try {
      const memRes = await fetch("/api/memory");
      const memData = await memRes.json();
      const mem = memData.memory || {};
      if (mem.nickname) nicknameInput.value = mem.nickname;
      const hist = mem.history || [];
      chatMessages.innerHTML = "";
      hist.slice(-16).forEach((entry) => {
        if (entry.user || entry.query) appendChatBubble("user", entry.user || entry.query);
        if (entry.response) appendChatBubble("mito", entry.response);
      });
    } catch (_) {}

    try {
      const netRes = await fetch("/api/network");
      const net = await netRes.json();
      if (window.isSecureContext) {
        micSecurityNote.textContent = "Secure context active — iPhone microphone ready!";
        httpsLink.classList.add("hidden");
      } else {
        micSecurityNote.textContent = "On iPhone, Safari requires HTTPS for live microphone access. Tap below once to enable voice mic:";
        if (net.https_url) {
          httpsLink.href = net.https_url;
          httpsLink.classList.remove("hidden");
        }
      }
    } catch (_) {}
  }

  // Sheets open/close
  function openSheet(sheet) {
    sheetBackdrop.classList.add("open");
    sheet.classList.add("open");
    if (sheet === servicesSheet) {
      refreshReminders();
    }
  }

  function closeSheets() {
    sheetBackdrop.classList.remove("open");
    chatSheet.classList.remove("open");
    servicesSheet.classList.remove("open");
  }

  // Event listeners
  startBtn.addEventListener("click", async () => {
    hasStarted = true;
    unlockAudio();
    launchCurtain.classList.add("hidden");
    triggerEntrance();
    await acquireWakeLock();
    await sendCommand("greet");
    if (handsFreeToggle.checked && micEnabled) {
      startRecognition();
    }
  });

  sleepOverlay.addEventListener("click", () => {
    unlockAudio();
    sendCommand("wake");
    if (handsFreeToggle.checked && micEnabled) {
      startRecognition();
    }
  });

  powerBtn.addEventListener("click", () => {
    unlockAudio();
    if (isAwake) {
      sendCommand("sleep");
    } else {
      sendCommand("wake");
    }
  });

  micBtn.addEventListener("click", () => {
    unlockAudio();
    if (isSpeaking) {
      stopSpeech();
      setState("listening", "Listening…");
      startRecognition();
      return;
    }
    if (!isAwake) {
      sendCommand("wake");
      return;
    }
    micEnabled = !micEnabled;
    if (micEnabled) {
      micBtn.classList.remove("muted");
      startRecognition();
      setState("listening", "I'm listening…");
    } else {
      stopRecognition();
      micBtn.classList.add("muted");
      setState("idle", "Mic paused. Tap mic or use Chat.");
    }
  });

  servicesBtn.addEventListener("click", () => openSheet(servicesSheet));
  chatBtn.addEventListener("click", () => openSheet(chatSheet));
  sheetBackdrop.addEventListener("click", closeSheets);
  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", closeSheets);
  });

  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const val = chatInput.value.trim();
    if (!val) return;
    chatInput.value = "";
    unlockAudio();
    sendMessage(val);
  });

  reminderForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const val = reminderInput.value.trim();
    if (!val) return;
    reminderInput.value = "";
    await fetch("/api/reminders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: val }),
    });
    refreshReminders();
  });

  document.querySelectorAll(".action-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      unlockAudio();
      closeSheets();
      const action = chip.getAttribute("data-action");
      const prompt = chip.getAttribute("data-prompt");
      if (action) {
        sendCommand(action);
      } else if (prompt) {
        sendMessage(prompt);
      }
    });
  });

  saveNicknameBtn.addEventListener("click", async () => {
    const nick = nicknameInput.value.trim();
    if (!nick) return;
    await fetch("/api/memory", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nickname: nick }),
    });
    saveNicknameBtn.textContent = "Saved!";
    setTimeout(() => (saveNicknameBtn.textContent = "Save"), 1400);
  });

  clearHistoryBtn.addEventListener("click", async () => {
    await fetch("/api/memory", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clear_history: true }),
    });
    chatMessages.innerHTML = "";
    closeSheets();
    captionText.textContent = "Memory cleared! Ready for a fresh chat.";
  });

  handsFreeToggle.addEventListener("change", () => {
    if (handsFreeToggle.checked && micEnabled && hasStarted) {
      startRecognition();
    } else {
      stopRecognition();
    }
  });

  // Boot
  buildStars();
  switchVideo("wave.png");
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }
  // Preload greeting text on launch curtain
  fetch("/api/greeting?wake=0")
    .then((r) => r.json())
    .then((d) => {
      if (d && d.greeting) launchGreetingPreview.textContent = d.greeting;
    })
    .catch(() => {});
  connectWS();
  loadMemoryAndNetwork();
  refreshReminders();
  // Pre-check HTTP connectivity
  fetch("/api/health")
    .then((r) => { if (r.ok) connDot.classList.remove("offline"); })
    .catch(() => connDot.classList.add("offline"));
})();
