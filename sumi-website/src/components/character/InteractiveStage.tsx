"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Hand, Laugh, Armchair, Moon, Sun, MessageCircle } from "lucide-react";
import { SumiCharacter, type SumiPose } from "./SumiCharacter";

interface InteractionAction {
  id: string;
  label: string;
  pose: SumiPose;
  line: string;
  icon: typeof Hand;
  badge: string;
}

const ACTIONS: InteractionAction[] = [
  {
    id: "wave",
    label: "Wave hello",
    pose: "wave",
    line: "Heyyy! Finally, you're here!",
    icon: Hand,
    badge: "Arm-only wave rig",
  },
  {
    id: "laugh",
    label: "Make her laugh",
    pose: "laugh",
    line: "Hehehe! What are you doing?",
    icon: Laugh,
    badge: "Joyful bounce",
  },
  {
    id: "sit",
    label: "Let her sit",
    pose: "sit",
    line: "Ahh, this is comfortable.",
    icon: Armchair,
    badge: "Rising cozy chair",
  },
  {
    id: "sleep",
    label: "Let her sleep",
    pose: "sleep",
    line: "Mmm... just five more minutes, okay?",
    icon: Moon,
    badge: "Cozy bed & breathing",
  },
  {
    id: "wake",
    label: "Wake her up",
    pose: "wave",
    line: "Good morninggg! Did you miss me?",
    icon: Sun,
    badge: "Instant wake",
  },
  {
    id: "talk",
    label: "Talk to SUMI",
    pose: "speak",
    line: "I'm listening, love — tell me everything on your mind today.",
    icon: MessageCircle,
    badge: "Expressive speech",
  },
];

export function InteractiveStage() {
  const [active, setActive] = useState<InteractionAction>(ACTIONS[0]);

  return (
    <section id="interact" className="relative px-6 py-28 sm:px-10">
      <div className="mx-auto max-w-6xl">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ duration: 0.7 }}
          className="mx-auto max-w-2xl text-center"
        >
          <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-blush-pastel">
            Interactive Preview
          </span>
          <h2 className="mt-4 text-4xl font-semibold tracking-[-0.03em] text-cream sm:text-5xl">
            She isn&apos;t just sitting there.
          </h2>
          <p className="mt-4 text-base text-cream/65 sm:text-lg">
            She&apos;s living, moving, listening and keeping you company.
          </p>
        </motion.div>

        <div className="glass-surface relative mt-14 grid grid-cols-1 items-center gap-10 overflow-hidden rounded-[36px] p-6 sm:p-10 lg:grid-cols-12">
          {/* Soft floor light */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -bottom-24 left-1/4 h-72 w-72 rounded-full bg-lavender-glow/20 blur-[100px]"
          />

          {/* Stage */}
          <div className="relative flex flex-col items-center justify-end pt-6 lg:col-span-6">
            <div className="mb-4 min-h-[58px] flex items-center justify-center">
              <AnimatePresence mode="wait">
                <motion.div
                  key={active.id}
                  initial={{ opacity: 0, y: 10, scale: 0.94 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -8, scale: 0.94 }}
                  transition={{ duration: 0.28 }}
                  className="max-w-xs rounded-2xl border border-white/15 bg-obsidian/90 px-5 py-3 text-center text-sm font-medium text-cream shadow-[0_14px_40px_rgba(0,0,0,0.45)]"
                >
                  {active.line}
                </motion.div>
              </AnimatePresence>
            </div>

            <div className="flex min-h-[370px] w-full items-end justify-center rounded-[28px] border border-white/[0.06] bg-[radial-gradient(circle_at_50%_75%,rgba(196,181,253,0.12),rgba(6,6,11,0.4)_70%)] pb-2">
              <SumiCharacter
                pose={active.pose}
                size="lg"
                onClick={() => {
                  const idx = ACTIONS.findIndex((a) => a.id === active.id);
                  setActive(ACTIONS[(idx + 1) % ACTIONS.length]);
                }}
              />
            </div>

            <span className="mt-4 font-mono text-[10px] uppercase tracking-[0.18em] text-cream/40">
              {active.badge} • simulated browser demo
            </span>
          </div>

          {/* Controls */}
          <div className="lg:col-span-6">
            <h3 className="text-lg font-semibold text-cream">
              Try a moment with SUMI
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-cream/60">
              Tap any action below to preview her transparent poses and expressions.
              The real installed macOS &amp; iPhone apps pair these with live voice,
              autonomous roaming, and memory.
            </p>

            <div className="mt-7 grid grid-cols-1 gap-3 sm:grid-cols-2">
              {ACTIONS.map((action) => {
                const Icon = action.icon;
                const isSelected = action.id === active.id;
                return (
                  <button
                    key={action.id}
                    type="button"
                    onClick={() => setActive(action)}
                    className={`group flex items-center gap-3.5 rounded-2xl border px-4 py-3.5 text-left transition ${
                      isSelected
                        ? "border-blush-pastel/50 bg-gradient-to-r from-blush-pastel/18 to-lavender-soft/12 text-cream shadow-[0_8px_30px_rgba(249,168,212,0.15)]"
                        : "border-white/10 bg-white/[0.03] text-cream/75 hover:border-white/25 hover:bg-white/[0.07] hover:text-cream"
                    }`}
                  >
                    <span
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border ${
                        isSelected
                          ? "border-blush-pastel/40 bg-blush-pastel/20 text-blush-soft"
                          : "border-white/10 bg-white/[0.05] text-cream/70"
                      }`}
                    >
                      <Icon className="h-4 w-4" />
                    </span>
                    <div>
                      <div className="text-sm font-medium">{action.label}</div>
                      <div className="text-[11px] text-cream/45">{action.badge}</div>
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="mt-6 rounded-2xl border border-amber-200/15 bg-amber-200/[0.04] px-4 py-3 text-xs leading-relaxed text-amber-100/75">
              Note: This web stage demonstrates simulated interactions using SUMI&apos;s
              actual character sprites. Full voice recognition, memory, and screen
              awareness run inside the installed desktop &amp; iPhone apps.
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
