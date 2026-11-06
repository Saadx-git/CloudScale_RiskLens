import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In dev, /api goes to the deployed API through a proxy target you set: VITE_API_TARGET=http://<alb-dns>
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": { target: process.env.VITE_API_TARGET ?? "http://localhost:8000", changeOrigin: true } } },
});
