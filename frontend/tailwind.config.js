const queueWidth = "52.001rem";
const panesWidth = "72rem";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        interface: ["Vazirmatn", "Tahoma", "sans-serif"],
      },
      fontSize: {
        page: "clamp(1.45rem, 3vw, 1.75rem)",
        section: "1.25rem",
      },
      borderRadius: {
        control: "0.75rem",
        panel: "1rem",
      },
      screens: {
        queue: queueWidth,
        "sign-in": "681px",
      },
      colors: {
        canvas: "#f5f7f9",
        surface: "#fff",
        ink: "#173247",
        muted: "#506876",
        line: "#dde6eb",
        control: "#647783",
        field: "#cbd8df",
        primary: "#00695f",
        "primary-soft": "#e4f3ef",
        "primary-ink": "#005a50",
        focus: "#00786e",
        selected: "#153c50",
        "neutral-bg": "#eef3f7",
        "message-own": "#dcf4ed",
        "neutral-text": "#385160",
        "info-bg": "#eaf2ff",
        "info-text": "#1d4e89",
        "warning-bg": "#fef4da",
        "warning-text": "#754609",
        "success-bg": "#e6f4eb",
        "success-text": "#16603e",
        "error-bg": "#feecef",
        "error-text": "#972836",
        danger: "#b02a3f",
        "assistant-bg": "#efe9fb",
        "assistant-text": "#6239a8",
      },
    },
  },
  plugins: [
    ({ addVariant }) => {
      addVariant("compact-controls", "@media (width < 680px)");
      addVariant(
        "sticky-queue",
        `@media (width >= ${queueWidth}) and (height >= 40rem)`,
      );
      addVariant(
        "panes",
        `@media (width >= ${panesWidth}) and (height >= 40rem)`,
      );
    },
  ],
};
