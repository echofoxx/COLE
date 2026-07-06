/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        cole: {
          bg: "#0b1120",
          panel: "#111a2e",
          edge: "#1e293b",
          accent: "#38bdf8",
        },
        classbar: "#007a33",
      },
    },
  },
  plugins: [],
};
