import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dashboard talks to the local ContinuityLab API (127.0.0.1:8765 by
// default). During development Vite proxies /api and /ws to the backend; in
// production the FastAPI app serves this build from dashboard/dist.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8765", changeOrigin: false },
      "/ws": { target: "ws://127.0.0.1:8765", ws: true },
    },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});