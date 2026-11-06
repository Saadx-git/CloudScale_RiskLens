export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "media",
  theme: {
    extend: {
      colors: { ink: { DEFAULT: "#16202e", soft: "#5b6778" }, brand: { DEFAULT: "#0b6b5c", dark: "#2fc0a6" } },
      fontFamily: { sans: ["Inter", "system-ui", "sans-serif"] },
    },
  },
  plugins: [],
};
