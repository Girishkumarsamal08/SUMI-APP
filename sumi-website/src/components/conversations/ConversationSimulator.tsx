"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { RefreshCw } from "lucide-react";
import { CONVERSATION_SCENARIOS } from "@/data/conversations";

export function ConversationSimulator() {
  const [scenarioIdx, setScenarioIdx] = useState(0);
  const [visibleCount, setVisibleCount] = useState(0);
  const scenario = CONVERSATION_SCENARIOS[scenarioIdx];

  useEffect(() => {
    setVisibleCount(0);
    const timers: ReturnType<typeof setTimeout>[] = [];
    scenario.messages.forEach((_, idx) => {
      timers.push(setTimeout(() => setVisibleCount(idx + 1), 350 + idx * 950));
    });
    return () => timers.forEach(clearTimeout);
  }, [scenarioIdx, scenario.messages]);

  const handleNext = () => {
    setScenarioIdx((i) => (i + 1) % CONVERSATION_SCENARIOS.length);
  };

  return (
    <section id="conversations" className="relative px-6 py-28 sm:px-10">
      <div className="mx-auto max-w-4xl">
        <div className="text-center">
          <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-blush-pastel">
            Conversation Simulator
          </span>
          <h2 className="mt-3 text-4xl font-semibold tracking-[-0.03em] text-cream sm:text-5xl">
            How she actually talks.
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-base text-cream/65">
            Predefined demonstration dialogues — no paid APIs called in the browser.
            Notice how her tone shifts effortlessly between Casual, Caring, and Assistant.
          </p>
        </div>

        <div className="glass-surface mt-12 overflow-hidden rounded-[32px] shadow-[0_24px_80px_rgba(0,0,0,0.5)]">
          {/* Header */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-black/30 px-6 py-4">
            <div className="flex items-center gap-3">
              <img
                src="/sumi-icon.png"
                alt="SUMI"
                className="h-9 w-9 rounded-full ring-1 ring-blush-pastel/40"
              />
              <div>
                <div className="text-sm font-semibold text-cream">SUMI</div>
                <div className="text-[11px] text-cream/50">
                  {scenario.label} • {scenario.mode} mode • {scenario.emotion}
                </div>
              </div>
            </div>

            <button
              type="button"
              onClick={handleNext}
              className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-4 py-2 text-xs font-medium text-cream transition hover:border-blush-pastel/50 hover:bg-blush-pastel/15"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Try another conversation
            </button>
          </div>

          {/* Messages */}
          <div className="flex min-h-[320px] flex-col gap-3.5 p-6 sm:p-8">
            <AnimatePresence initial={false}>
              {scenario.messages.slice(0, visibleCount).map((m, i) => (
                <motion.div
                  key={`${scenario.id}-${i}`}
                  initial={{ opacity: 0, y: 12, scale: 0.97 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
                  className={`flex ${m.sender === "user" ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed sm:text-[15px] ${
                      m.sender === "user"
                        ? "rounded-br-md bg-gradient-to-br from-lavender-glow/85 to-blush-rose/80 text-white"
                        : "rounded-bl-md border border-white/10 bg-white/[0.07] text-cream"
                    }`}
                  >
                    {m.text}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>

            {/* Typing indicator between turns */}
            {visibleCount < scenario.messages.length &&
              scenario.messages[visibleCount]?.sender === "sumi" && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="flex items-center gap-1.5 self-start rounded-2xl border border-white/10 bg-white/[0.05] px-4 py-3"
                >
                  {[0, 1, 2].map((dot) => (
                    <motion.span
                      key={dot}
                      animate={{ opacity: [0.3, 1, 0.3], y: [0, -3, 0] }}
                      transition={{ duration: 0.9, repeat: Infinity, delay: dot * 0.16 }}
                      className="h-1.5 w-1.5 rounded-full bg-blush-pastel"
                    />
                  ))}
                </motion.div>
              )}
          </div>

          {/* Scenario pills */}
          <div className="flex flex-wrap gap-2 border-t border-white/10 bg-black/20 px-6 py-4">
            {CONVERSATION_SCENARIOS.map((s, idx) => (
              <button
                key={s.id}
                type="button"
                onClick={() => setScenarioIdx(idx)}
                className={`rounded-full px-3 py-1 text-[11px] font-medium transition ${
                  idx === scenarioIdx
                    ? "bg-cream text-midnight"
                    : "border border-white/10 bg-white/[0.03] text-cream/60 hover:text-cream"
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
