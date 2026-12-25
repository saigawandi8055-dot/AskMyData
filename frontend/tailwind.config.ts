import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        royalBlue: "var(--color-royal-blue)",
        royalPurple: "var(--color-royal-purple)",
        indigoBrand: "var(--color-indigo)",
        goldAccent: "var(--color-gold)",
        lavender: "var(--color-lavender)",
        blush: "var(--color-blush)",
        ink: "var(--color-ink)",
        success: "var(--color-success)",
        surface: "var(--color-surface)",
        surfaceMuted: "var(--color-surface-muted)",
        borderSoft: "var(--color-border)",
        textMuted: "var(--color-text-muted)",
        // Backwards-compatible aliases used across existing components
        navy: "var(--color-ink)",
        slateBlue: "var(--color-text-secondary)",
        mutedBlue: "var(--color-text-muted)",
        softGrey: "var(--color-border)",
        offWhite: "var(--color-lavender)",
        tealAccent: "var(--color-indigo)",
      },
      fontFamily: {
        sans: ["var(--font-plus-jakarta)", "Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
      },
      borderRadius: {
        card: "20px",
        hero: "24px",
      },
      boxShadow: {
        soft: "0 8px 30px -12px rgba(30, 27, 75, 0.12), 0 2px 8px -2px rgba(30, 58, 138, 0.06)",
        glow: "0 14px 40px -12px rgba(91, 33, 182, 0.35)",
      },
      backgroundImage: {
        "royal-gradient": "linear-gradient(135deg, #1E3A8A 0%, #4338CA 50%, #5B21B6 100%)",
        "hero-wash": "radial-gradient(circle at 12% 18%, rgba(253, 242, 248, 0.95) 0%, rgba(245, 243, 255, 0.95) 55%, rgba(238, 242, 255, 0.9) 100%)",
      },
    },
  },
  plugins: [],
};

export default config;
