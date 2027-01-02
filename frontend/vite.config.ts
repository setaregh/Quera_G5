import { defineConfig } from "vitest/config";
import tailwind from "@tailwindcss/vite";

const proxy = { "/api": "http://127.0.0.1:8000" };

export default defineConfig({
  plugins: [tailwind()],
  resolve: { alias: { "@": "/src" } },
  server: { proxy },
  preview: { proxy },
  test: { environment: "jsdom", setupFiles: "src/tests/setup.ts" },
});
