/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"IBM Plex Sans"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        // Graphite ramp: surfaces stay grey, verdict colours carry the meaning.
        sunk: "#0f0f10",
        page: "#141415",
        card: "#19191b",
        raised: "#232325",
        line: "rgba(237, 237, 237, 0.08)",
        fg: "#ededed",
        fg2: "#a1a1a6",
        fg3: "#85858b",
        // Steel blue: selection, focus and the one action that matters.
        accent: { DEFAULT: "#7ea6f0", ink: "#0f1a2e" },
        trusted: "#4cc38a",
        caution: "#e2a336",
        highrisk: "#e5484d",
      },
      borderColor: { DEFAULT: "rgba(237, 237, 237, 0.08)" },
      transitionTimingFunction: { out: "cubic-bezier(0.22, 1, 0.36, 1)" },
    },
  },
  plugins: [],
};
