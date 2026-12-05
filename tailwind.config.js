/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        mai: {
          forest: '#102b24',
          green: '#1f6b4f',
          lime: '#c7e36b',
          cream: '#f7f7f1',
        },
      },
    },
  },
  plugins: [],
}
