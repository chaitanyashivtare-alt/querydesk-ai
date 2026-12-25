import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// During development, requests to the FastAPI backend are forwarded to it,
// so the browser never needs CORS settings.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/ask": "http://127.0.0.1:8000",
      "/health": "http://127.0.0.1:8000",
    },
  },
});
