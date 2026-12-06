/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        mai: {
          forest: '#183B59',
          green: '#2DBE69',
          lime: '#D7F36B',
          orange: '#FF6B2E',
          red: '#F04438',
          yellow: '#FFD447',
          blue: '#183B59',
          cream: '#FFF8ED',
        },
      },
    },
  },
  plugins: [],
}
