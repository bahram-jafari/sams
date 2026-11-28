/** Design tokens (NFR-ACC-003: every text/background pair below is at least 4.5:1). */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#1b2330',          // body text on paper: 15:1
        muted: '#4f5b6c',        // secondary text on white: 7:1
        paper: '#f5f6f8',
        line: '#d5dbe4',
        lapis: { 50: '#eaf0fa', 100: '#d3e0f5', 600: '#2a5db0', 700: '#1d4c8f', 800: '#173d74', 900: '#112c55' },
        teal: { 50: '#e6f4f3', 700: '#0b6b66' },
        saffron: { 50: '#fdf3de', 800: '#7a4b00' },
        danger: { 50: '#fdecea', 700: '#a3200f' },
        ok: { 50: '#e5f4ec', 700: '#126338' },
      },
      fontFamily: {
        display: ['"Iowan Old Style"', '"Palatino Linotype"', 'Palatino', 'Georgia', 'serif'],
        sans: ['system-ui', '-apple-system', '"Segoe UI"', 'Roboto', '"Helvetica Neue"', 'Arial', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
