import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          charts: ["recharts"],
          ui: ["@radix-ui/react-dialog"],
          state: ["@tanstack/react-query", "i18next", "react-i18next"],
          react: ["react", "react-dom", "react-router-dom"],
        },
      },
    },
  },
  server: {
    port: 5174,
    proxy: {
      "/api": process.env.FITNESS_PROXY_TARGET || "http://127.0.0.1:8001",
    },
  },
});
