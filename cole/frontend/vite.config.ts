import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The API base is read at runtime from window/env; in dev we proxy /api to the
// backend so no cross-origin config is needed. Air-gap friendly (no CDNs).
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.COLE_API_TARGET || "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
