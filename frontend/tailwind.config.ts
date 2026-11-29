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
        display: ['"Fraunces Variable"', '"Noto Sans Devanagari"', "Georgia", "serif"],
        body: ['"Inter Variable"', '"Noto Sans Devanagari"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        soft: "var(--shadow-3)",
        lift: "var(--shadow-4)",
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
