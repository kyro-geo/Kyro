import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class", ".dark"],
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        white: "rgb(var(--fg) / <alpha-value>)",
        ink: { 950: "rgb(var(--ink-950) / <alpha-value>)", 900: "rgb(var(--ink-900) / <alpha-value>)", 850: "rgb(var(--ink-850) / <alpha-value>)", 800: "rgb(var(--ink-800) / <alpha-value>)", 700: "rgb(var(--ink-700) / <alpha-value>)", 600: "rgb(var(--ink-600) / <alpha-value>)" },
        mist: { 100: "rgb(var(--mist-100) / <alpha-value>)", 300: "rgb(var(--mist-300) / <alpha-value>)", 400: "rgb(var(--mist-400) / <alpha-value>)", 500: "rgb(var(--mist-500) / <alpha-value>)" },
        iris: { 300: "rgb(var(--iris-300) / <alpha-value>)", 400: "rgb(var(--iris-400) / <alpha-value>)", 500: "rgb(var(--iris-500) / <alpha-value>)", 600: "rgb(var(--iris-600) / <alpha-value>)", 700: "rgb(var(--iris-700) / <alpha-value>)" },
        ember: { 400: "#f5a35c", 500: "#e88a3a" },
        leaf: { 400: "#5fd69a", 500: "#34c27e" },
        rose: { 400: "#f47a8a", 500: "#e85a6e" },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        display: ["var(--font-display)", "var(--font-sans)", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      boxShadow: {
        lift: "var(--shadow-lift)",
        glow: "0 10px 30px -10px rgb(var(--iris-500) / .5)",
      },
      keyframes: {
        shimmer: { "100%": { transform: "translateX(100%)" } },
        float: { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-10px)" } },
      },
      animation: {
        shimmer: "shimmer 1.6s cubic-bezier(.16,1,.3,1) infinite",
        float: "float 7s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
export default config;
