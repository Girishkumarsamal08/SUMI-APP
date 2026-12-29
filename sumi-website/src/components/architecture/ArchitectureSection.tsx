"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { ARCHITECTURE_MODULES, type ArchitectureModule } from "@/data/features";

export function ArchitectureSection() {
  const [selected, setSelected] = useState<ArchitectureModule>(ARCHITECTURE_MODULES[0]);

  return (
    <section id="architecture" className="relative px-6 py-28 sm:px-10">
      <div className="mx-auto max-w-6xl">
        <div className="mx-auto max-w-2xl text-center">
          <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-blush-pastel">
            Architecture
          </span>
          <h2 className="mt-3 text-4xl font-semibold tracking-[-0.03em] text-cream sm:text-5xl">
            Beautiful on the outside.{" "}
            <span className="font-serif font-normal italic text-lavender-soft">
              Intelligent underneath.
            </span>
          </h2>
          <p className="mt-4 text-base text-cream/65">
            Hover or tap any module in SUMI&apos;s ecosystem to inspect how her
            personality, memory, emotion, voice, and 3D character stay in sync.
          </p>
        </div>

        <div className="mt-16 grid grid-cols-1 items-center gap-12 lg:grid-cols-12">
          {/* Orbital SVG Ecosystem */}
          <div className="relative mx-auto aspect-square w-full max-w-[440px] lg:col-span-7">
            <svg viewBox="0 0 400 400" className="h-full w-full">
              <circle cx="200" cy="200" r="142" fill="none" stroke="rgba(255,255,255,0.08)" strokeDasharray="4 6" />
              <circle cx="200" cy="200" r="92" fill="none" stroke="rgba(196,181,253,0.12)" />
              {ARCHITECTURE_MODULES.map((mod) => {
                const rad = (mod.angle * Math.PI) / 180;
                const x = 200 + Math.cos(rad) * 142;
                const y = 200 + Math.sin(rad) * 142;
                const isActive = mod.id === selected.id;
                return (
                  <line
                    key={`line-${mod.id}`}
                    x1="200"
                    y1="200"
                    x2={x}
                    y2={y}
                    stroke={isActive ? mod.color : "rgba(255,255,255,0.12)"}
                    strokeWidth={isActive ? 2 : 1}
                  />
                );
              })}
            </svg>

            {/* Center hub */}
            <div className="absolute left-1/2 top-1/2 flex h-24 w-24 -translate-x-1/2 -translate-y-1/2 flex-col items-center justify-center rounded-full border border-white/20 bg-obsidian shadow-[0_0_50px_rgba(196,181,253,0.28)]">
              <img src="/sumi-icon.png" alt="SUMI Core" className="h-14 w-14 rounded-full" />
            </div>

            {/* Interactive nodes */}
            {ARCHITECTURE_MODULES.map((mod) => {
              const rad = (mod.angle * Math.PI) / 180;
              const left = 50 + Math.cos(rad) * 35.5;
              const top = 50 + Math.sin(rad) * 35.5;
              const isActive = mod.id === selected.id;
              return (
                <button
                  key={mod.id}
                  type="button"
                  onMouseEnter={() => setSelected(mod)}
                  onClick={() => setSelected(mod)}
                  style={{
                    left: `${left}%`,
                    top: `${top}%`,
                    borderColor: isActive ? mod.color : "rgba(255,255,255,0.14)",
                  }}
                  className={`absolute -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded-full border bg-obsidian/95 px-3 py-1.5 text-[11px] font-medium transition ${
                    isActive ? "z-20 scale-110 text-cream shadow-xl" : "z-10 text-cream/70 hover:text-cream"
                  }`}
                >
                  {mod.name}
                </button>
              );
            })}
          </div>

          {/* Detail card */}
          <motion.div
            key={selected.id}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.3 }}
            className="glass-surface rounded-[32px] p-8 lg:col-span-5"
          >
            <span
              className="inline-block rounded-full px-3 py-1 font-mono text-[10px] uppercase tracking-[0.18em] text-midnight"
              style={{ backgroundColor: selected.color }}
            >
              {selected.role}
            </span>
            <h3 className="mt-5 text-2xl font-semibold text-cream">{selected.name}</h3>
            <p className="mt-3 text-sm leading-relaxed text-cream/70">
              {selected.description}
            </p>
            <div className="mt-6 grid grid-cols-2 gap-2">
              {ARCHITECTURE_MODULES.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setSelected(m)}
                  className={`rounded-xl border px-3 py-2 text-left text-[11px] transition ${
                    m.id === selected.id
                      ? "border-white/30 bg-white/10 text-cream"
                      : "border-white/[0.06] bg-white/[0.02] text-cream/55 hover:text-cream"
                  }`}
                >
                  {m.name}
                </button>
              ))}
            </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
