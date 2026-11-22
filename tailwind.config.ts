import type { Config } from "tailwindcss";

// Palette: ink-blue studio dark, with a cool "monitor" cyan for actions
// and a warm "tungsten" amber reserved for timing / status highlights.
const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 950: "#0f1116", 900: "#14161c", 800: "#1b1f28", 700: "#262b37", 600: "#343b4b" },
        mist: { 100: "#e8eaf0", 300: "#b4bac8", 500: "#8a92a6" },
        monitor: { DEFAULT: "#5cc8d7", dim: "#2f7d89" },
        tungsten: "#f2b24a",
        signal: { ok: "#6fcf97", bad: "#f2786b" },
      },
      fontFamily: {
        display: ['"Bahnschrift"', '"Segoe UI Variable Display"', '"Segoe UI"', "system-ui", "sans-serif"],
        body: ['"Segoe UI Variable Text"', '"Segoe UI"', "system-ui", "sans-serif"],
        mono: ['"Cascadia Mono"', "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
