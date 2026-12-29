export interface SumiFeature {
  id: string;
  title: string;
  description: string;
  tag: string;
  icon:
    | "sparkles"
    | "message"
    | "audio"
    | "brain"
    | "map"
    | "monitor"
    | "bell"
    | "laptop"
    | "smartphone"
    | "shield";
  size?: "wide" | "tall" | "normal";
  accent: string;
}

export const SUMI_FEATURES: SumiFeature[] = [
  {
    id: "character",
    title: "Living 3D Character",
    description:
      "Transparent, borderless presence that waves her arm, laughs, sits on her cozy chair, strolls across your screen, and naps in bed.",
    tag: "Presence",
    icon: "sparkles",
    size: "wide",
    accent: "from-blush-pastel/20 to-lavender-soft/10",
  },
  {
    id: "conversations",
    title: "Natural Conversations",
    description:
      "One-by-one multi-turn flow with context retention, deduplication, and natural endings — never robotic Q&A.",
    tag: "Dialogue",
    icon: "message",
    accent: "from-lavender-soft/20 to-transparent",
  },
  {
    id: "voice",
    title: "Emotional Voice",
    description:
      "Expressive pacing, pitch modulation, and warm tone across excited, caring, playful, and sleepy moods.",
    tag: "Audio",
    icon: "audio",
    accent: "from-blush-rose/20 to-transparent",
  },
  {
    id: "memory",
    title: "Personal Memory",
    description:
      "Five structured layers remembering preferences, routines, projects, people, and conversations you ask her to keep.",
    tag: "Continuity",
    icon: "brain",
    size: "wide",
    accent: "from-violet-500/20 to-blush-pastel/10",
  },
  {
    id: "location",
    title: "Location Intelligence",
    description:
      "Understands real places — colleges, malls, markets, airports, hospitals — and asks curiously about unfamiliar ones.",
    tag: "Context",
    icon: "map",
    accent: "from-sky-400/15 to-transparent",
  },
  {
    id: "screen",
    title: "Desktop Awareness",
    description:
      "Sees your active window and inspects live screenshots on demand when you ask what's on screen or where something is.",
    tag: "Vision",
    icon: "monitor",
    accent: "from-emerald-400/15 to-transparent",
  },
  {
    id: "reminders",
    title: "Daily Reminders",
    description:
      "Multi-turn reminders with due times, personal shopping lists, and quiet-hours-aware gentle nudges.",
    tag: "Routine",
    icon: "bell",
    accent: "from-amber-300/15 to-transparent",
  },
  {
    id: "macos",
    title: "macOS Integration",
    description:
      "Native Sumi.app menu bar companion with drag/tap reactions, window targeting, and local voice engine.",
    tag: "Desktop",
    icon: "laptop",
    accent: "from-lavender-soft/15 to-transparent",
  },
  {
    id: "iphone",
    title: "iPhone Companion",
    description:
      "Installable Wi-Fi PWA ready immediately plus an XcodeGen-ready native SwiftUI project with screen wake lock.",
    tag: "Mobile",
    icon: "smartphone",
    accent: "from-blush-pastel/15 to-transparent",
  },
  {
    id: "privacy",
    title: "Privacy & Security",
    description:
      "Explicit OS permissions, local face enrollment, protected API keys, and clear disclosure of optional cloud AI.",
    tag: "Trust",
    icon: "shield",
    accent: "from-indigo-400/20 to-transparent",
  },
];

export interface ArchitectureModule {
  id: string;
  name: string;
  role: string;
  description: string;
  angle: number;
  color: string;
}

export const ARCHITECTURE_MODULES: ArchitectureModule[] = [
  {
    id: "personality",
    name: "Personality Engine",
    role: "Voice & Identity",
    description: "Controls Casual, Caring, and Assistant modes, cute pet-name rotation, and anti-repetition phrasing.",
    angle: -90,
    color: "#f9a8d4",
  },
  {
    id: "conversation",
    name: "Conversation Manager",
    role: "Turn State Machine",
    description: "Coordinates IDLE → LISTENING → PROCESSING → RESPONDING → FOLLOW_UP with multi-turn slot filling.",
    angle: -45,
    color: "#c4b5fd",
  },
  {
    id: "emotion",
    name: "Emotional Context",
    role: "Feeling Detection",
    description: "Reads cues like excitement, fatigue, stress, or boredom to shape dialogue, expression, and speech cadence.",
    angle: 0,
    color: "#fb7185",
  },
  {
    id: "memory",
    name: "Personal Memory",
    role: "5-Layer Continuity",
    description: "Stores short-term turns, long-term facts, preferences, projects, and user-editable memories.",
    angle: 45,
    color: "#a78bfa",
  },
  {
    id: "location",
    name: "Location Intelligence",
    role: "Place Understanding",
    description: "Resolves landmarks, categories, departure/arrival flows, and remembers familiar places with permission.",
    angle: 90,
    color: "#7dd3fc",
  },
  {
    id: "voice",
    name: "Voice Engine",
    role: "Listen & Speak",
    description: "Echo-free macOS speech recognition, barge-in handling, and emotion-modulated TTS synthesis.",
    angle: 135,
    color: "#6ee7b7",
  },
  {
    id: "visual",
    name: "Visual Character Engine",
    role: "Living 3D Sprite Rig",
    description: "Drives autonomous desktop roaming, isolated arm-only waving, rising chair, and cozy breathing bed.",
    angle: 180,
    color: "#fcd34d",
  },
  {
    id: "tasks",
    name: "Task Manager",
    role: "Daily Assistance",
    description: "Handles due-time reminders, shopping lists, and respectful quiet-hours proactive check-ins.",
    angle: -135,
    color: "#f0abfc",
  },
];
