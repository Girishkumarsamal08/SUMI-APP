import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        midnight: "#06060b",
        obsidian: "#0b0b14",
        lavender: {
          soft: "#c4b5fd",
          glow: "#a78bfa",
          deep: "#6d28d9",
        },
        blush: {
          soft: "#fbcfe8",
          pastel: "#f9a8d4",
          rose: "#f472b6",
        },
        cream: "#fff7f2",
      },
      fontFamily: {
        sans: ["var(--font-jakarta)", "system-ui", "sans-serif"],
        serif: ["var(--font-serif)", "Georgia", "serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
