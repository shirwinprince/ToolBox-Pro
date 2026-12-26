/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#eef2ff',
          100: '#dde5ff',
          200: '#c1ceff',
          300: '#98adff',
          400: '#6882ff',
          500: '#3f58f5',
          600: '#273ad8',
          700: '#1f2da8',
          800: '#1e2a5e',
          900: '#141d42',
          950: '#0b1026',
        },
        brand: {
          50: '#f5f3ff',
          100: '#ede9fe',
          200: '#ddd6fe',
          300: '#c4b5fd',
          400: '#a78bfa',
          500: '#8b5cf6',
          600: '#7c3aed',
          700: '#6d28d9',
          800: '#5b21b6',
          900: '#4c1d95',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 2px 0 rgba(15, 23, 42, 0.04), 0 4px 16px -4px rgba(30, 42, 94, 0.06)',
        'card-hover': '0 4px 10px -2px rgba(15, 23, 42, 0.06), 0 14px 28px -8px rgba(109, 40, 217, 0.14)',
        soft: '0 2px 12px rgba(15, 23, 42, 0.05)',
      },
    },
  },
  plugins: [],
}
