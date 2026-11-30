import type { Config } from "tailwindcss";

// Colours are Radix Colors steps (contrast-guaranteed scales), exposed as Tailwind tokens.
const scale = (name: string) =>
  Object.fromEntries(Array.from({ length: 12 }, (_, i) => [String(i + 1), `var(--${name}-${i + 1})`]));

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        sand: scale("sand"),
        orange: scale("orange"),
        amber: scale("amber"),
        grass: scale("grass"),
        red: scale("red"),
        yellow: scale("yellow"),
      },
      fontFamily: {
        display: ['"Inter Variable"', '"Noto Sans Devanagari"', "system-ui", "sans-serif"],
        body: ['"Inter Variable"', '"Noto Sans Devanagari"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(28, 25, 20, 0.04), 0 4px 12px -2px rgba(28, 25, 20, 0.06)",
        bar: "0 -8px 24px -12px rgba(28, 25, 20, 0.12)",
      },
      transitionTimingFunction: {
        out3: "var(--ease-out-3)",
        spring: "var(--ease-spring-3)",
      },
    },
  },
  plugins: [],
};
export default config;
