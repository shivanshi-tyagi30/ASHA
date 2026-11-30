/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background: '#F7F5F0',
        surface: '#FFFEFA',
        surfaceMuted: '#EFECE5',
        textPrimary: '#242321',
        textSecondary: '#625E58',
        textDisabled: '#76716A',
        borderSubtle: '#DED9CF',
        controlBorder: '#817A70',
        accent: {
          DEFAULT: '#6B4EFF',
          pressed: '#5439D6',
          subtle: '#EEE9FF',
        },
        onAccent: '#FFFFFF',
        success: {
          DEFAULT: '#286346',
          subtle: '#E7F1E9',
        },
        warning: {
          DEFAULT: '#805500',
          subtle: '#FFF1D6',
        },
        error: {
          DEFAULT: '#AD3434',
          subtle: '#FBEAEA',
        },
      },
      borderRadius: {
        'control': '14px',
        'card': '20px',
        'sheet': '28px',
        'chip': '9999px',
      },
      boxShadow: {
        'subtle': '0 4px 16px rgba(0, 0, 0, 0.06)',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
        serif: ['Georgia', 'Cambria', 'serif'],
      },
      spacing: {
        'card': '20px',
      }
    },
  },
  plugins: [],
}
