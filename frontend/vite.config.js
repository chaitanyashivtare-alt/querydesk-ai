import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// During development, requests to the FastAPI backend are forwarded to it,
// so the browser never needs CORS settings.
const backend = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/ask": backend,
      "/faq": backend,
      "/books": backend,
      "/health": backend,
      "/lessons": backend,
      "/quiz": backend,
    },
  },
});
