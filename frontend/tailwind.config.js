/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Style 1 tokens. Legacy names are remapped so older screens follow the flat palette:
        // `cream` was the text colour on dark, now it is ink; `ink` was the page, now it is milk.
        gold: "#C93A38",
        gold2: "#2457B8",
        ink: "#FFF5DE",
        cream: "#161B3D",
        dusk: "#F4E9CC",
        lime: { DEFAULT: "#79D13C", d: "#3F8F14", l: "#E8FBCF" },
        sun: { DEFAULT: "#FFC22E", d: "#D18E00", l: "#FFF0B8" },
        coral: { DEFAULT: "#FF6159", d: "#C93A38", l: "#FFD1CC" },
        milk: "#FFF5DE",
        night: "#2F3A8F",
        navy: "#161B3D",
      },
      fontFamily: {
        display: ["Unbounded", "Onest", "system-ui", "sans-serif"],
        sans: ["Onest", "system-ui", "sans-serif"],
      },
      boxShadow: {
        glow: "0 4px 0 #161B3D",
        edge: "0 4px 0 #161B3D",
      },
    },
  },
  plugins: [],
};
