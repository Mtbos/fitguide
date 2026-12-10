import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#07100b",
        panel: "#0e1a12",
        panelHi: "#142318",
        line: "#1f3a26",
        accent: { DEFAULT: "#22c55e", soft: "#86efac", dim: "#14532d" },
        warn: "#f5b942",
        danger: "#f87171",
      },
      fontFamily: {
        sans: ["system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
