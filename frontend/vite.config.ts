import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Siehe https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    host: true, // erlaubt Zugriff von außerhalb des Containers (Docker)
    port: 5173,
  },
});
