/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#f4f3ff",
          100: "#ebe9fe",
          200: "#d9d6fe",
          300: "#bdb4fe",
          400: "#9b8afb",
          500: "#7a62f4",
          600: "#6548e8",
          700: "#5535cc",
          800: "#482eaa",
          900: "#3d298b",
          950: "#251857",
        },
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 2px 8px rgba(15, 23, 42, 0.04), 0 1px 2px rgba(15, 23, 42, 0.03)",
        elevated: "0 14px 36px rgba(30, 41, 59, 0.10)",
        brand: "0 8px 20px rgba(101, 72, 232, 0.20)",
      },
      transitionDuration: {
        150: "150ms",
      },
    },
  },
  plugins: [],
};
