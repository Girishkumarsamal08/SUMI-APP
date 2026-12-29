"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Menu, X, Github } from "lucide-react";

const LINKS = [
  { href: "#experience", label: "Experience" },
  { href: "#conversations", label: "Conversations" },
  { href: "#features", label: "Features" },
  { href: "#architecture", label: "Technology" },
  { href: "#privacy", label: "Privacy" },
];

export function Navbar() {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 36);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header className="fixed left-0 right-0 top-0 z-40 px-4 pt-4 sm:px-6">
      <nav
        className={`mx-auto flex max-w-6xl items-center justify-between rounded-full px-4 py-2.5 transition-all duration-500 ${
          scrolled
            ? "glass-surface shadow-[0_12px_40px_rgba(0,0,0,0.45)]"
            : "border border-transparent bg-transparent"
        }`}
      >
        <a href="#top" className="flex items-center gap-2.5">
          <img
            src="/sumi-icon.png"
            alt="SUMI logo"
            className="h-8 w-8 rounded-full ring-1 ring-white/20"
          />
          <span className="text-sm font-semibold tracking-[0.2em] text-cream">
            SUMI
          </span>
        </a>

        <div className="hidden items-center gap-7 md:flex">
          {LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="text-xs font-medium text-cream/70 transition hover:text-cream"
            >
              {link.label}
            </a>
          ))}
        </div>

        <div className="hidden items-center gap-3 md:flex">
          <a
            href="https://github.com/Girishkumarsamal08/SUMI-APP"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-cream/90 transition hover:border-blush-pastel/40 hover:bg-white/10"
          >
            <Github className="h-3.5 w-3.5" />
            GitHub
          </a>
        </div>

        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-label="Toggle menu"
          className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-white/15 bg-white/5 text-cream md:hidden"
        >
          {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
        </button>
      </nav>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.2 }}
            className="glass-surface mx-auto mt-2 flex max-w-6xl flex-col gap-1 rounded-3xl p-4 md:hidden"
          >
            {LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={() => setOpen(false)}
                className="rounded-xl px-3 py-2.5 text-sm text-cream/85 transition hover:bg-white/10"
              >
                {link.label}
              </a>
            ))}
            <a
              href="https://github.com/Girishkumarsamal08/SUMI-APP"
              target="_blank"
              rel="noreferrer"
              className="mt-2 inline-flex items-center justify-center gap-2 rounded-full bg-cream px-4 py-2.5 text-sm font-semibold text-midnight"
            >
              <Github className="h-4 w-4" />
              View on GitHub
            </a>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}
