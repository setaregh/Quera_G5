import { defineConfig } from "vite";
import tailwind from "@tailwindcss/vite";
const proxy = { "/api": "http://127.0.0.1:8000" };
export default defineConfig({
  plugins: [tailwind()],
  server: { proxy },
  preview: { proxy },
});
