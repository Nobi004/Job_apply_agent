/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: "#182b30",
        muted: "#59686b",
        paper: "#faf9f5",
        navy: {
          900: "#faf9f5",
          800: "#f0f0e9",
          700: "#eeece4",
          600: "#e6e6de",
        },
        glass: {
          bg: "#ffffff",
          border: "#dedfd7",
          hover: "#dedfd7",
          active: "#eeece4",
        },
        accent: {
          blue: "#d74622",
          purple: "#c43e1e",
          green: "#34724e",
          amber: "#98640f",
          red: "#b72f36",
        },
      },
      backdropBlur: {
        glass: "20px",
      },
      boxShadow: {
        glass: "0 8px 32px rgba(24, 43, 48, 0.06)",
        "glass-sm": "0 4px 16px rgba(24, 43, 48, 0.04)",
        "glass-lg": "0 12px 48px rgba(24, 43, 48, 0.08)",
      },
      borderRadius: {
        glass: "16px",
        "glass-sm": "12px",
        "glass-lg": "24px",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      animation: {
        "shimmer": "shimmer 2s infinite linear",
        "fade-in": "fadeIn 0.3s ease-out",
        "slide-up": "slideUp 0.3s ease-out",
      },
      keyframes: {
        shimmer: {
          "0%": { backgroundPosition: "-200% 0" },
          "100%": { backgroundPosition: "200% 0" },
        },
        fadeIn: {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        slideUp: {
          "0%": { opacity: "0", transform: "translateY(10px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
    },
  },
  plugins: [],
}
