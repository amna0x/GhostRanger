/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Semantic tokens (shadcn-style), driven by CSS vars for theme inversion.
        border: 'hsl(var(--border) / <alpha-value>)',
        input: 'hsl(var(--input) / <alpha-value>)',
        ring: 'hsl(var(--ring) / <alpha-value>)',
        background: 'hsl(var(--background) / <alpha-value>)',
        foreground: 'hsl(var(--foreground) / <alpha-value>)',
        primary: {
          DEFAULT: 'hsl(var(--primary) / <alpha-value>)',
          foreground: 'hsl(var(--primary-foreground) / <alpha-value>)',
        },
        muted: {
          DEFAULT: 'hsl(var(--muted) / <alpha-value>)',
          foreground: 'hsl(var(--muted-foreground) / <alpha-value>)',
        },
        accent: {
          DEFAULT: 'hsl(var(--accent) / <alpha-value>)',
          foreground: 'hsl(var(--accent-foreground) / <alpha-value>)',
        },
        card: {
          DEFAULT: 'hsl(var(--card) / <alpha-value>)',
          foreground: 'hsl(var(--card-foreground) / <alpha-value>)',
        },
        destructive: {
          DEFAULT: 'hsl(var(--destructive) / <alpha-value>)',
          foreground: 'hsl(var(--destructive-foreground) / <alpha-value>)',
        },

        // Unified palette orange (Liquid Lava #F56E0F). All `orange-*` classes
        // resolve to this single hue so the UI uses one orange everywhere.
        orange: {
          50:  '#FFF3E8',
          100: '#FFE3CC',
          200: '#FFC79A',
          300: '#FBA767',
          400: '#F88B3D',
          500: '#F56E0F',
          600: '#D85F0A',
          700: '#B14E08',
          800: '#8A3D06',
          900: '#5E2A04',
        },
        // App-specific monochrome system (strict): same idea, but kept for existing classnames.
        shell: 'hsl(var(--background) / <alpha-value>)',
        obsidian: 'hsl(var(--background) / <alpha-value>)',
        critical: 'hsl(var(--primary) / <alpha-value>)',
        suspicious: 'hsl(var(--muted-foreground) / <alpha-value>)',
        normal: 'hsl(var(--border) / <alpha-value>)',
        bg: {
          900: 'hsl(var(--background) / <alpha-value>)',
          800: 'hsl(var(--card) / <alpha-value>)',
          700: 'hsl(var(--muted) / <alpha-value>)',
          600: 'hsl(var(--muted-foreground) / <alpha-value>)',
        },
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'Segoe UI Variable', 'Segoe UI', 'sans-serif'],
        mono: ['"Geist Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'monospace'],
      },
      boxShadow: {
        neon: '0 0 0 1px rgba(255, 255, 255, 0.06), 0 14px 44px rgba(0, 0, 0, 0.65)',
        'neon-strong': '0 0 0 1px rgba(255, 255, 255, 0.10), 0 18px 60px rgba(0, 0, 0, 0.75)',
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'fade-in': 'fadeIn 0.4s ease-out',
        'slide-in': 'slideIn 0.4s ease-out',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        slideIn: {
          '0%': { opacity: '0', transform: 'translateX(-12px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
      },
    },
  },
  plugins: [require('@tailwindcss/container-queries')],
};
