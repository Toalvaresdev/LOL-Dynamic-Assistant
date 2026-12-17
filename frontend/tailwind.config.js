/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        obsidian: "#070B14",
        hud: {
          panel: "#0E1525",
          card: "#131C31",
          border: "#1F2C47",
        },
        hextech: {
          gold: "#C8AA6E",
          goldLight: "#F0E6D2",
          cyan: "#0AC8B9",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      boxShadow: {
        hextech: "0 0 24px rgba(200, 170, 110, 0.14)",
        buy: "0 0 20px rgba(16, 185, 129, 0.22)",
      },
    },
  },
  plugins: [],
};
