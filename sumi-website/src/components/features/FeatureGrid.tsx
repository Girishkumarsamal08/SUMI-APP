"use client";

import { motion } from "framer-motion";
import {
  Sparkles,
  MessageCircle,
  AudioWaveform,
  Brain,
  MapPin,
  Monitor,
  Bell,
  Laptop,
  Smartphone,
  ShieldCheck,
} from "lucide-react";
import { SUMI_FEATURES, type SumiFeature } from "@/data/features";

const ICONS: Record<SumiFeature["icon"], typeof Sparkles> = {
  sparkles: Sparkles,
  message: MessageCircle,
  audio: AudioWaveform,
  brain: Brain,
  map: MapPin,
  monitor: Monitor,
  bell: Bell,
  laptop: Laptop,
  smartphone: Smartphone,
  shield: ShieldCheck,
};

export function FeatureGrid() {
  return (
    <section id="features" className="relative px-6 py-28 sm:px-10">
      <div className="mx-auto max-w-6xl">
        <div className="max-w-2xl">
          <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-lavender-soft">
            Capabilities
          </span>
          <h2 className="mt-3 text-4xl font-semibold tracking-[-0.03em] text-cream sm:text-5xl">
            Everything she brings to your day.
          </h2>
        </div>

        <div className="mt-14 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
          {SUMI_FEATURES.map((feat, idx) => {
            const Icon = ICONS[feat.icon];
            const isWide = feat.size === "wide";
            return (
              <motion.article
                key={feat.id}
                initial={{ opacity: 0, y: 18 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.5, delay: idx * 0.04 }}
                className={`group relative overflow-hidden rounded-[26px] border border-white/10 bg-obsidian/70 p-6 transition duration-300 hover:-translate-y-1 hover:border-white/25 ${
                  isWide ? "lg:col-span-2" : ""
                }`}
              >
                <div
                  aria-hidden="true"
                  className={`pointer-events-none absolute inset-0 bg-gradient-to-br ${feat.accent} opacity-60 transition duration-500 group-hover:opacity-100`}
                />
                <div className="relative z-10 flex h-full flex-col justify-between gap-6">
                  <div className="flex items-start justify-between">
                    <span className="flex h-11 w-11 items-center justify-center rounded-2xl border border-white/15 bg-white/[0.06] text-cream">
                      <Icon className="h-5 w-5" />
                    </span>
                    <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-cream/45">
                      {feat.tag}
                    </span>
                  </div>
                  <div>
                    <h3 className="text-lg font-semibold text-cream">{feat.title}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-cream/65">
                      {feat.description}
                    </p>
                  </div>
                </div>
              </motion.article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
