"use client";

import { Lock, Shield, KeyRound, UserCheck, Cloud } from "lucide-react";

const PILLARS = [
  { icon: Lock, title: "Local Storage Where Supported", text: "Memories, reminders, shopping lists, places, and optional face descriptors live on your Mac." },
  { icon: Shield, title: "Explicit OS Permissions", text: "Microphone, speech recognition, camera, and screen recording always require your macOS or iOS consent." },
  { icon: KeyRound, title: "Protected Credentials", text: "API keys stay in your local .env file and are never shipped to or exposed inside this website." },
  { icon: UserCheck, title: "User-Controlled Memory", text: "Inspect, correct, or delete anything SUMI has remembered at any time." },
  { icon: Cloud, title: "Honest Cloud Integrations", text: "Conversational AI and optional TTS/place lookups use configured external providers when online (e.g. Gemini, Groq, ElevenLabs)." },
];

export function PrivacySection() {
  return (
    <section id="privacy" className="relative px-6 py-28 sm:px-10">
      <div className="mx-auto max-w-6xl">
        <div className="glass-surface overflow-hidden rounded-[36px] p-8 sm:p-12">
          <div className="grid grid-cols-1 gap-12 lg:grid-cols-12">
            <div className="lg:col-span-5">
              <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-emerald-300">
                Privacy &amp; Trust
              </span>
              <h2 className="mt-4 text-4xl font-semibold tracking-[-0.03em] text-cream sm:text-5xl">
                Your world.{" "}
                <span className="font-serif font-normal italic text-lavender-soft">
                  Your privacy.
                </span>
              </h2>
              <p className="mt-4 text-sm leading-relaxed text-cream/65 sm:text-base">
                Intimate companionship demands honesty about where data goes. Local
                features stay on your device; cloud models are optional and clearly
                separated from this static web showcase.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:col-span-7">
              {PILLARS.map((p) => {
                const Icon = p.icon;
                return (
                  <div
                    key={p.title}
                    className="rounded-2xl border border-white/10 bg-midnight/60 p-5"
                  >
                    <Icon className="h-5 w-5 text-emerald-300" />
                    <h3 className="mt-3 text-sm font-semibold text-cream">{p.title}</h3>
                    <p className="mt-1.5 text-xs leading-relaxed text-cream/60">{p.text}</p>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
