export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  // Dark is the only theme: <html class="dark"> is set in index.html, so any dark: variant is always on.
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        bg: "#070b14", surface: "#0b1220", raised: "#111a2b", line: "#1c2a40",
        ink: { DEFAULT: "#e6edf7", soft: "#8da2bd" },
        brand: { DEFAULT: "#2fc0a6", dark: "#2fc0a6" },
        up: "#34d399", down: "#f87171", warn: "#fbbf24",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "IBM Plex Mono", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      keyframes: {
        shimmer: { "100%": { transform: "translateX(100%)" } },
        ticker: { "0%": { transform: "translateX(0)" }, "100%": { transform: "translateX(-50%)" } },
        drift: { "0%,100%": { backgroundPosition: "0% 50%" }, "50%": { backgroundPosition: "100% 50%" } },
      },
      animation: { ticker: "ticker 45s linear infinite", drift: "drift 8s ease-in-out infinite" },
    },
  },
  plugins: [],
};
