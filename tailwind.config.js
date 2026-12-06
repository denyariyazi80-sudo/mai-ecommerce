/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        mai: {
          forest: '#183B59',
          green: '#FF713D',
          lime: '#C8F169',
          cream: '#FFF8ED',
        },
      },
    },
  },
  plugins: [],
}
