"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { MapPin, Eye, ShieldCheck, Laptop, Smartphone, Volume2 } from "lucide-react";
import { PLACE_EXAMPLES } from "@/data/conversations";
import { SumiCharacter, type SumiPose } from "../character/SumiCharacter";

const MEMORY_NODES = [
  { label: "Preferences", x: 18, y: 22 },
  { label: "ITER & Places", x: 82, y: 24 },
  { label: "Routines", x: 14, y: 70 },
  { label: "Projects", x: 84, y: 72 },
  { label: "Reminders", x: 50, y: 12 },
  { label: "Shared Stories", x: 50, y: 88 },
];

const VOICE_MOODS = [
  { id: "excited", label: "Excited", rate: "1.12x", pitch: "+6 Hz", desc: "Brighter, faster, sparkling energy for good news.", color: "#f9a8d4", amp: [14, 34, 22, 42, 18, 38, 26, 40, 16, 30, 20, 36] },
  { id: "caring", label: "Caring", rate: "0.90x", pitch: "Soft", desc: "Unhurried, tender, reassuring pace when you're tired.", color: "#c4b5fd", amp: [10, 16, 12, 20, 14, 18, 12, 16, 10, 14, 12, 16] },
  { id: "playful", label: "Playful", rate: "1.06x", pitch: "+4 Hz", desc: "Light teasing rhythm with warm little pauses.", color: "#fda4af", amp: [12, 28, 16, 34, 22, 30, 14, 32, 18, 26, 14, 28] },
  { id: "assistant", label: "Assistant", rate: "1.00x", pitch: "Clear", desc: "Crisp, organized delivery for tasks and reminders.", color: "#7dd3fc", amp: [12, 22, 18, 26, 20, 24, 18, 26, 16, 22, 14, 20] },
  { id: "sleepy", label: "Sleepy", rate: "0.82x", pitch: "Gentle", desc: "Whisper-soft cadence as she curls into bed.", color: "#a5b4fc", amp: [6, 10, 8, 12, 7, 10, 6, 9, 6, 8, 5, 7] },
];

const DESKTOP_STATES: { id: string; label: string; pose: SumiPose; left: string; bottom: string }[] = [
  { id: "roam", label: "Roaming", pose: "walk", left: "18%", bottom: "14%" },
  { id: "wave", label: "Waving", pose: "wave", left: "44%", bottom: "14%" },
  { id: "chair", label: "On her chair", pose: "sit", left: "66%", bottom: "14%" },
  { id: "bed", label: "Cozy nap", pose: "sleep", left: "72%", bottom: "12%" },
];

export function ExperienceStorytelling() {
  const [selectedPlace, setSelectedPlace] = useState(PLACE_EXAMPLES[0]);
  const [voiceMood, setVoiceMood] = useState(VOICE_MOODS[0]);
  const [desktopState, setDesktopState] = useState(DESKTOP_STATES[1]);

  return (
    <section id="experience" className="relative space-y-32 px-6 py-24 sm:px-10">
      {/* A — She remembers you */}
      <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-14 lg:grid-cols-12">
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.7 }}
          className="lg:col-span-5"
        >
          <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-lavender-soft">
            01 • Memory
          </span>
          <h2 className="mt-4 text-3xl font-semibold leading-tight tracking-[-0.03em] text-cream sm:text-5xl">
            Every conversation becomes part of{" "}
            <span className="font-serif font-normal italic text-blush-soft">your story.</span>
          </h2>
          <p className="mt-5 text-base leading-relaxed text-cream/65">
            SUMI remembers your preferences, important conversations, familiar
            places and everyday routines, helping your relationship feel continuous
            rather than starting from zero.
          </p>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, scale: 0.96 }}
          whileInView={{ opacity: 1, scale: 1 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.8 }}
          className="glass-surface relative aspect-[4/3] w-full overflow-hidden rounded-[32px] lg:col-span-7"
        >
          <svg viewBox="0 0 100 100" className="absolute inset-0 h-full w-full" preserveAspectRatio="none">
            {MEMORY_NODES.map((n, i) => (
              <motion.line
                key={n.label}
                x1="50"
                y1="50"
                x2={n.x}
                y2={n.y}
                stroke="rgba(196,181,253,0.38)"
                strokeWidth="0.35"
                strokeDasharray="1.5 1.5"
                initial={{ opacity: 0 }}
                whileInView={{ opacity: 1 }}
                viewport={{ once: true }}
                transition={{ duration: 0.9, delay: i * 0.1 }}
              />
            ))}
          </svg>

          {/* Center glowing SUMI hub */}
          <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2">
            <div className="absolute inset-0 animate-pulse rounded-full bg-blush-pastel/30 blur-2xl" />
            <img
              src="/sumi-icon.png"
              alt="SUMI memory core"
              className="relative h-20 w-20 rounded-full ring-2 ring-blush-pastel/50 shadow-[0_0_40px_rgba(249,168,212,0.35)]"
            />
          </div>

          {MEMORY_NODES.map((n, i) => (
            <motion.div
              key={n.label}
              initial={{ opacity: 0, scale: 0.85 }}
              whileInView={{ opacity: 1, scale: 1 }}
              viewport={{ once: true }}
              transition={{ duration: 0.5, delay: 0.25 + i * 0.08 }}
              style={{ left: `${n.x}%`, top: `${n.y}%` }}
              className="absolute -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded-full border border-white/15 bg-obsidian/90 px-3.5 py-1.5 text-xs font-medium text-cream/90 shadow-lg"
            >
              {n.label}
            </motion.div>
          ))}
        </motion.div>
      </div>

      {/* B — She understands your world */}
      <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-14 lg:grid-cols-12">
        <motion.div
          initial={{ opacity: 0, scale: 0.96 }}
          whileInView={{ opacity: 1, scale: 1 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.8 }}
          className="glass-surface relative order-2 aspect-[4/3] w-full overflow-hidden rounded-[32px] p-6 lg:order-1 lg:col-span-7"
        >
          {/* Minimal stylized vector map grid */}
          <div
            aria-hidden="true"
            className="absolute inset-0 opacity-25"
            style={{
              backgroundImage:
                "linear-gradient(to right, rgba(255,255,255,0.12) 1px, transparent 1px), linear-gradient(to bottom, rgba(255,255,255,0.12) 1px, transparent 1px)",
              backgroundSize: "44px 44px",
            }}
          />

          {PLACE_EXAMPLES.map((p) => {
            const active = p.id === selectedPlace.id;
            return (
              <button
                key={p.id}
                type="button"
                onClick={() => setSelectedPlace(p)}
                style={{ left: `${p.coords.x}%`, top: `${p.coords.y}%` }}
                className={`absolute -translate-x-1/2 -translate-y-1/2 inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? "z-20 scale-110 border-blush-pastel/70 bg-blush-pastel/25 text-cream shadow-[0_0_26px_rgba(249,168,212,0.4)]"
                    : "z-10 border-white/15 bg-obsidian/85 text-cream/70 hover:border-white/35 hover:text-cream"
                }`}
              >
                <MapPin className="h-3.5 w-3.5 text-blush-pastel" />
                {p.name}
              </button>
            );
          })}

          {/* Dialogue overlay */}
          <AnimatePresence mode="wait">
            <motion.div
              key={selectedPlace.id}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.25 }}
              className="absolute bottom-5 left-5 right-5 z-20 space-y-2 rounded-2xl border border-white/15 bg-obsidian/95 p-4 backdrop-blur-xl"
            >
              <div className="text-[11px] font-mono uppercase tracking-wider text-lavender-soft">
                {selectedPlace.category} • {selectedPlace.name}
              </div>
              <div className="text-xs text-cream/60">YOU: &ldquo;{selectedPlace.userLine}&rdquo;</div>
              <div className="text-sm font-medium text-cream">SUMI: &ldquo;{selectedPlace.sumiReply}&rdquo;</div>
            </motion.div>
          </AnimatePresence>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 24 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.7 }}
          className="order-1 lg:order-2 lg:col-span-5"
        >
          <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-sky-300">
            02 • Place Intelligence
          </span>
          <h2 className="mt-4 text-3xl font-semibold leading-tight tracking-[-0.03em] text-cream sm:text-5xl">
            Tell her where you&apos;re going.{" "}
            <span className="font-serif font-normal italic text-lavender-soft">She gets it.</span>
          </h2>
          <p className="mt-5 text-base leading-relaxed text-cream/65">
            Tap a destination on the map to preview how SUMI reacts differently to
            college, shopping malls, airports, cafes, and returning home — and asks
            curiously whenever a place is unfamiliar.
          </p>
        </motion.div>
      </div>

      {/* C — A voice with personality */}
      <div className="mx-auto max-w-6xl">
        <div className="glass-surface overflow-hidden rounded-[36px] p-8 sm:p-12">
          <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12">
            <div className="lg:col-span-6">
              <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-blush-pastel">
                03 • Voice
              </span>
              <h2 className="mt-4 text-3xl font-semibold leading-tight tracking-[-0.03em] text-cream sm:text-5xl">
                Not robotic. Not repetitive.{" "}
                <span className="font-serif font-normal italic text-blush-soft">Just SUMI.</span>
              </h2>
              <p className="mt-4 text-base text-cream/65">
                Expressive speech pacing, emotional voice modulation, natural pauses,
                multi-turn flow, and smooth interruption handling — switch moods to
                see how her delivery adapts.
              </p>

              <div className="mt-7 flex flex-wrap gap-2">
                {VOICE_MOODS.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setVoiceMood(m)}
                    className={`rounded-full border px-4 py-2 text-xs font-medium transition ${
                      voiceMood.id === m.id
                        ? "border-blush-pastel/60 bg-blush-pastel/20 text-cream"
                        : "border-white/15 bg-white/[0.03] text-cream/65 hover:border-white/30 hover:text-cream"
                    }`}
                  >
                    {m.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="lg:col-span-6">
              <div className="rounded-3xl border border-white/10 bg-midnight/80 p-7">
                <div className="mb-6 flex items-center justify-between text-xs font-mono text-cream/60">
                  <span className="inline-flex items-center gap-2">
                    <Volume2 className="h-4 w-4" style={{ color: voiceMood.color }} />
                    {voiceMood.label} profile
                  </span>
                  <span>
                    {voiceMood.rate} • {voiceMood.pitch}
                  </span>
                </div>

                <div className="flex h-28 items-center justify-center gap-2">
                  {voiceMood.amp.map((h, idx) => (
                    <motion.span
                      key={`${voiceMood.id}-${idx}`}
                      animate={{ height: [Math.max(8, h * 0.45), h * 2.1, Math.max(8, h * 0.55)] }}
                      transition={{
                        duration: voiceMood.id === "sleepy" ? 1.8 : voiceMood.id === "excited" ? 0.55 : 0.9,
                        repeat: Infinity,
                        delay: idx * 0.06,
                        ease: "easeInOut",
                      }}
                      style={{ backgroundColor: voiceMood.color }}
                      className="w-2 rounded-full opacity-90 sm:w-2.5"
                    />
                  ))}
                </div>

                <p className="mt-6 text-center text-sm text-cream/70">{voiceMood.desc}</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* D — She lives on your desktop */}
      <div className="mx-auto max-w-6xl">
        <div className="mb-10 flex flex-col items-start justify-between gap-6 md:flex-row md:items-end">
          <div className="max-w-xl">
            <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-lavender-soft">
              04 • Desktop Presence
            </span>
            <h2 className="mt-3 text-3xl font-semibold tracking-[-0.03em] text-cream sm:text-5xl">
              Your desktop just got a little more alive.
            </h2>
          </div>
          <div className="flex flex-wrap gap-2">
            {DESKTOP_STATES.map((st) => (
              <button
                key={st.id}
                type="button"
                onClick={() => setDesktopState(st)}
                className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
                  desktopState.id === st.id
                    ? "border-lavender-soft/60 bg-lavender-soft/20 text-cream"
                    : "border-white/15 bg-white/[0.03] text-cream/65 hover:text-cream"
                }`}
              >
                {st.label}
              </button>
            ))}
          </div>
        </div>

        {/* Cinematic macOS mockup */}
        <div className="relative h-[420px] w-full overflow-hidden rounded-[32px] border border-white/15 bg-[radial-gradient(circle_at_30%_25%,rgba(167,139,250,0.22),transparent_55%),radial-gradient(circle_at_75%_65%,rgba(249,168,212,0.18),transparent_50%),#0a0a14] shadow-[0_30px_90px_rgba(0,0,0,0.65)] sm:h-[480px]">
          {/* macOS menu bar */}
          <div className="flex h-8 items-center justify-between border-b border-white/10 bg-black/45 px-4 text-[11px] text-cream/70 backdrop-blur-md">
            <div className="flex items-center gap-4">
              <span className="font-semibold text-cream"></span>
              <span>Finder</span>
              <span>File</span>
              <span>Edit</span>
            </div>
            <div className="flex items-center gap-3 font-mono text-[10px]">
              <span className="rounded-full bg-blush-pastel/20 px-2 py-0.5 text-blush-soft">Sumi</span>
              <span>12:48 AM</span>
            </div>
          </div>

          {/* Faux blurred workspace window */}
          <div className="absolute left-8 top-16 hidden w-[46%] rounded-2xl border border-white/10 bg-white/[0.04] p-5 backdrop-blur-md md:block">
            <div className="mb-4 flex gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-rose-400/70" />
              <span className="h-2.5 w-2.5 rounded-full bg-amber-300/70" />
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/70" />
            </div>
            <div className="space-y-2.5">
              <div className="h-2.5 w-2/3 rounded bg-white/10" />
              <div className="h-2.5 w-5/6 rounded bg-white/[0.07]" />
              <div className="h-2.5 w-1/2 rounded bg-lavender-soft/20" />
              <div className="h-2.5 w-3/4 rounded bg-white/[0.07]" />
              <div className="h-2.5 w-2/5 rounded bg-blush-pastel/20" />
            </div>
          </div>

          {/* Moving transparent SUMI */}
          <motion.div
            animate={{ left: desktopState.left, bottom: desktopState.bottom }}
            transition={{ type: "spring", stiffness: 70, damping: 16 }}
            className="absolute -translate-x-1/2"
          >
            <SumiCharacter pose={desktopState.pose} size="md" />
          </motion.div>

          {/* macOS Dock */}
          <div className="absolute bottom-3 left-1/2 flex -translate-x-1/2 items-center gap-3 rounded-2xl border border-white/15 bg-black/50 px-4 py-2 backdrop-blur-xl">
            <div className="h-8 w-8 rounded-lg bg-sky-400/30" />
            <div className="h-8 w-8 rounded-lg bg-amber-300/30" />
            <img src="/sumi-icon.png" alt="Sumi dock icon" className="h-8 w-8 rounded-lg ring-1 ring-blush-pastel/60" />
            <div className="h-8 w-8 rounded-lg bg-emerald-400/30" />
            <div className="h-8 w-8 rounded-lg bg-lavender-soft/30" />
          </div>
        </div>
      </div>

      {/* E — She sees your world */}
      <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-14 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-emerald-300">
            05 • Screen Awareness
          </span>
          <h2 className="mt-4 text-3xl font-semibold leading-tight tracking-[-0.03em] text-cream sm:text-5xl">
            Your screen isn&apos;t a{" "}
            <span className="font-serif font-normal italic text-lavender-soft">mystery anymore.</span>
          </h2>
          <p className="mt-5 text-base leading-relaxed text-cream/65">
            Active application awareness and on-demand screenshot understanding
            let SUMI help with what you&apos;re actually looking at — only when you
            ask, with explicit macOS permission.
          </p>
          <ul className="mt-6 space-y-2.5 text-sm text-cream/75">
            <li className="flex items-center gap-2.5">
              <Eye className="h-4 w-4 text-emerald-300" /> Active app &amp; window position awareness
            </li>
            <li className="flex items-center gap-2.5">
              <ShieldCheck className="h-4 w-4 text-emerald-300" /> On-demand screenshot capture — never continuous spying
            </li>
          </ul>
        </div>

        <div className="glass-surface rounded-[32px] p-6 lg:col-span-7">
          <div className="rounded-2xl border border-white/10 bg-midnight/85 p-5">
            <div className="mb-4 flex items-center justify-between border-b border-white/10 pb-3 text-xs font-mono text-cream/55">
              <span>Active: VS Code — AssistantService.py</span>
              <span className="rounded-full bg-emerald-400/15 px-2.5 py-0.5 text-emerald-300">On-demand</span>
            </div>
            <div className="space-y-2 font-mono text-xs text-cream/55">
              <div><span className="text-lavender-soft">def</span> analyze_live_screen(question):</div>
              <div className="pl-4 text-cream/40"># Captures only when you ask</div>
              <div className="rounded-lg border border-blush-pastel/35 bg-blush-pastel/10 px-3 py-2 text-cream">
                &ldquo;SUMI, where is the error on my screen?&rdquo;
              </div>
              <div className="pt-2 text-sm font-sans text-cream/90">
                &ldquo;You&apos;re in AssistantService.py right now — that line expects a 3-tuple return instead of 2! Want me to explain it softly?&rdquo;
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* F — Mac to iPhone */}
      <div className="mx-auto max-w-6xl text-center">
        <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-blush-pastel">
          06 • Everywhere
        </span>
        <h2 className="mt-3 text-3xl font-semibold tracking-[-0.03em] text-cream sm:text-5xl">
          From your Mac to your iPhone.
        </h2>
        <p className="mx-auto mt-4 max-w-xl text-base text-cream/65">
          Sumi.app floats transparently across your Mac desktop, while the iPhone
          companion keeps her awake on your phone over local Wi-Fi.
        </p>

        <div className="mt-12 grid grid-cols-1 items-center gap-8 md:grid-cols-12">
          <div className="glass-surface flex flex-col items-center rounded-[32px] p-8 md:col-span-7">
            <div className="mb-4 inline-flex items-center gap-2 font-mono text-[11px] text-cream/60">
              <Laptop className="h-4 w-4 text-lavender-soft" /> macOS • Sumi.app
            </div>
            <div className="flex h-64 w-full items-end justify-center rounded-2xl border border-white/10 bg-[radial-gradient(circle_at_50%_70%,rgba(196,181,253,0.16),#07070e)] pb-2">
              <SumiCharacter pose="wave" size="md" />
            </div>
          </div>

          <div className="glass-surface flex flex-col items-center rounded-[32px] p-8 md:col-span-5">
            <div className="mb-4 inline-flex items-center gap-2 font-mono text-[11px] text-cream/60">
              <Smartphone className="h-4 w-4 text-blush-pastel" /> iPhone • PWA &amp; SwiftUI
            </div>
            <div className="relative flex h-64 w-36 flex-col items-center justify-end overflow-hidden rounded-[28px] border-2 border-white/20 bg-[radial-gradient(circle_at_50%_55%,rgba(249,168,212,0.2),#05050a)] pb-2 shadow-2xl">
              <div className="absolute top-2 h-3 w-12 rounded-full bg-black" />
              <SumiCharacter pose="laugh" size="sm" />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
