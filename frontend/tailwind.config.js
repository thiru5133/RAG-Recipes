/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#17140F',
        surface: '#211D17',
        surface2: '#29241C',
        border: '#383226',
        text: '#F1EAE0',
        muted: '#948A7C',
        faint: '#6C6355',
        accent: '#E8B34C',
        accentSoft: '#3A2F1B',
        herb: '#7A9471',
        herbSoft: '#26301F',
      },
      fontFamily: {
        serif: ['Fraunces', 'serif'],
        sans: ['Inter', 'sans-serif'],
      },
      borderRadius: {
        sm: '6px',
        md: '10px',
        lg: '16px',
      },
    },
  },
  plugins: [],
}
