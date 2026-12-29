"use client";

import { useState, useRef } from "react";
import { motion, useMotionValue, useSpring, useTransform } from "framer-motion";
import { ArrowDown, Sparkles } from "lucide-react";
import { SumiCharacter, type SumiPose } from "../character/SumiCharacter";

export function HeroSection() {
  const [heroPose, setHeroPose] = useState<SumiPose>("wave");
  const [whisper, setWhisper] = useState<string | null>(null);
  const containerRef = useRef<HTMLElement | null>(null);

  const mouseX = useMotionValue(0);
  const mouseY = useMotionValue(0);
  const springX = useSpring(mouseX, { stiffness: 60, damping: 18 });
  const springY = useSpring(mouseY, { stiffness: 60, damping: 18 });

  const charX = useTransform(springX, [-0.5, 0.5], [-16, 16]);
  const charY = useTransform(springY, [-0.5, 0.5], [-10, 10]);
  const auraX = useTransform(springX, [-0.5, 0.5], [26, -26]);
  const auraY = useTransform(springY, [-0.5, 0.5], [18, -18]);

  const handleMove = (e: React.MouseEvent<HTMLElement>) => {
    const rect = containerRef.current?.getBoundingClientRect();
    if (!rect) return;
    mouseX.set((e.clientX - rect.left) / rect.width - 0.5);
    mouseY.set((e.clientY - rect.top) / rect.height - 0.5);
  };

  const handleClickCharacter = () => {
    const next: SumiPose = heroPose === "laugh" ? "wave" : "laugh";
    setHeroPose(next);
    setWhisper(next === "laugh" ? "Hehehe! Glad you stopped by." : "Heyyy! Finally, you're here.");
    setTimeout(() => setWhisper(null), 2600);
  };

  return (
    <section
      id="top"
      ref={containerRef}
      onMouseMove={handleMove}
      className="relative flex min-h-screen w-full items-center overflow-hidden px-6 pb-20 pt-28 sm:px-10"
    >
      {/* Ambient cinematic light pools */}
      <motion.div
        style={{ x: auraX, y: auraY }}
        aria-hidden="true"
        className="pointer-events-none absolute right-[6%] top-[14%] h-[420px] w-[420px] rounded-full bg-lavender-glow/20 blur-[120px] sm:h-[560px] sm:w-[560px]"
      />
      <motion.div
        style={{ x: charX, y: charY }}
        aria-hidden="true"
        className="pointer-events-none absolute bottom-[8%] right-[16%] h-[320px] w-[320px] rounded-full bg-blush-pastel/20 blur-[110px]"
      />

      <div className="relative z-10 mx-auto grid w-full max-w-6xl grid-cols-1 items-center gap-12 lg:grid-cols-12">
        {/* Left editorial copy */}
        <div className="lg:col-span-7">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
            className="mb-7 inline-flex items-center gap-2.5 rounded-full border border-white/15 bg-white/[0.04] px-3.5 py-1.5 backdrop-blur-md"
          >
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-400" />
            </span>
            <span className="font-mono text-[11px] uppercase tracking-[0.16em] text-cream/80">
              Alive on your desktop
            </span>
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 22 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.08, ease: [0.22, 1, 0.36, 1] }}
            className="text-5xl font-semibold leading-[1.03] tracking-[-0.035em] text-cream sm:text-6xl lg:text-[78px]"
          >
            Not just an AI.
            <span className="mt-2 block font-serif font-normal italic tracking-[-0.01em] text-gradient-sumi">
              Someone who stays.
            </span>
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.75, delay: 0.2 }}
            className="mt-7 max-w-xl text-base leading-relaxed text-cream/70 sm:text-lg"
          >
            Meet SUMI — your living AI companion. She listens, remembers,
            understands, and brings a little warmth into your everyday life.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.75, delay: 0.32 }}
            className="mt-9 flex flex-wrap items-center gap-4"
          >
            <a
              href="#interact"
              className="group inline-flex items-center gap-2 rounded-full bg-cream px-7 py-3.5 text-sm font-semibold text-midnight shadow-[0_12px_40px_rgba(249,168,212,0.22)] transition hover:-translate-y-0.5 hover:bg-blush-soft"
            >
              <Sparkles className="h-4 w-4 transition group-hover:rotate-12" />
              Meet SUMI
            </a>
            <a
              href="#experience"
              className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.04] px-7 py-3.5 text-sm font-medium text-cream/90 backdrop-blur-md transition hover:border-lavender-soft/40 hover:bg-white/[0.08]"
            >
              Explore her world
            </a>
          </motion.div>

          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.8, delay: 0.5 }}
            className="mt-6 font-mono text-[11px] tracking-wide text-cream/40"
          >
            Tip: click or hover SUMI to see her react.
          </motion.p>
        </div>

        {/* Right living 3D SUMI */}
        <motion.div
          style={{ x: charX, y: charY }}
          initial={{ opacity: 0, scale: 0.94, y: 28 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          transition={{ duration: 1.0, delay: 0.16, ease: [0.16, 1, 0.3, 1] }}
          className="relative flex flex-col items-center justify-center lg:col-span-5"
        >
          {/* Floating playful whisper bubble on click */}
          <div className="mb-2 min-h-[38px]">
            {whisper && (
              <motion.div
                initial={{ opacity: 0, y: 8, scale: 0.92 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                className="glass-surface rounded-full px-4 py-1.5 text-xs font-medium text-cream shadow-lg"
              >
                {whisper}
              </motion.div>
            )}
          </div>

          <div
            onMouseEnter={() => {
              setHeroPose("laugh");
              setWhisper("Hehe, hi there!");
            }}
            onMouseLeave={() => {
              setHeroPose("wave");
              setWhisper(null);
            }}
            className="relative flex items-end justify-center"
          >
            {/* Subtle halo ring behind her */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute bottom-12 h-[300px] w-[300px] rounded-full border border-white/[0.07] bg-gradient-to-t from-blush-pastel/10 via-lavender-soft/10 to-transparent blur-[1px] sm:h-[360px] sm:w-[360px]"
            />
            <SumiCharacter pose={heroPose} size="hero" onClick={handleClickCharacter} />
          </div>
        </motion.div>
      </div>

      {/* Scroll indicator */}
      <motion.a
        href="#interact"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.9, duration: 0.8 }}
        aria-label="Scroll to interactive preview"
        className="absolute bottom-7 left-1/2 hidden -translate-x-1/2 flex-col items-center gap-2 text-cream/45 transition hover:text-cream/80 sm:flex"
      >
        <span className="font-mono text-[10px] uppercase tracking-[0.22em]">Scroll</span>
        <motion.span
          animate={{ y: [0, 5, 0] }}
          transition={{ duration: 1.8, repeat: Infinity, ease: "easeInOut" }}
        >
          <ArrowDown className="h-3.5 w-3.5" />
        </motion.span>
      </motion.a>
    </section>
  );
}
