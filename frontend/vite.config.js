import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [
    vue(),
    tailwindcss(),
  ],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: {
    proxy: {
      "/auth": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/products": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/orders": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/payments": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/admin": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/rider": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/reviews": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/disputes": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/detect": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/uploads": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
