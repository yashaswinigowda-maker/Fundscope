/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        navy: "#050B2C",
        surface: "#0A1650",
        accent: "#1E6BFF",
        cyan: "#22D3EE",
        mint: "#22E39A",
        violet: "#8B5CF6",
        amber: "#FBBF24",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
