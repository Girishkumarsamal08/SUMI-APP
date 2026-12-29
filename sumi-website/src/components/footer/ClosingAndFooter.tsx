"use client";

import { motion } from "framer-motion";
import { Github, Sparkles } from "lucide-react";
import { SumiCharacter } from "../character/SumiCharacter";

export function ClosingAndFooter() {
  return (
    <>
      {/* Final Emotional CTA */}
      <section className="relative overflow-hidden px-6 pb-20 pt-24 sm:px-10">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute left-1/2 top-1/2 h-[440px] w-[440px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-blush-pastel/20 blur-[130px]"
        />
        <div className="relative z-10 mx-auto flex max-w-4xl flex-col items-center text-center">
          <motion.div
            initial={{ opacity: 0, y: 24 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.7 }}
          >
            <SumiCharacter pose="wave" size="md" />
          </motion.div>

          <h2 className="mt-6 text-4xl font-semibold leading-[1.08] tracking-[-0.03em] text-cream sm:text-6xl">
            Somewhere between technology{" "}
            <span className="font-serif font-normal italic text-gradient-sumi">
              and companionship.
            </span>
          </h2>
          <p className="mt-5 max-w-lg text-base text-cream/65 sm:text-lg">
            She&apos;s SUMI. And she&apos;s here to make everyday life a little warmer.
          </p>

          <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
            <a
              href="https://github.com/Girishkumarsamal08/SUMI-APP"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-full bg-cream px-7 py-3.5 text-sm font-semibold text-midnight transition hover:-translate-y-0.5 hover:bg-blush-soft"
            >
              <Sparkles className="h-4 w-4" />
              Discover SUMI
            </a>
            <a
              href="#experience"
              className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.04] px-7 py-3.5 text-sm font-medium text-cream/90 transition hover:bg-white/[0.1]"
            >
              Explore the experience
            </a>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/10 px-6 py-12 sm:px-10">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-8 md:flex-row">
          <div className="flex items-center gap-3">
            <img src="/sumi-icon.png" alt="SUMI" className="h-8 w-8 rounded-full ring-1 ring-white/20" />
            <span className="text-sm font-semibold tracking-[0.2em] text-cream">SUMI</span>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-6 text-xs text-cream/60">
            <a href="#top" className="transition hover:text-cream">About</a>
            <a href="#experience" className="transition hover:text-cream">Experience</a>
            <a href="#features" className="transition hover:text-cream">Features</a>
            <a href="#architecture" className="transition hover:text-cream">Technology</a>
            <a href="#privacy" className="transition hover:text-cream">Privacy</a>
            <a
              href="https://github.com/Girishkumarsamal08/SUMI-APP"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 transition hover:text-cream"
            >
              <Github className="h-3.5 w-3.5" /> GitHub
            </a>
            <a href="https://github.com/Girishkumarsamal08" target="_blank" rel="noreferrer" className="transition hover:text-cream">
              Contact
            </a>
          </div>

          <p className="text-xs text-cream/45">© 2026 SUMI. Made with love.</p>
        </div>
      </footer>
    </>
  );
}
