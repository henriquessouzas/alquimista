import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Em desenvolvimento, a tela roda em :5173 e repassa as chamadas para a API em :8000.
const api = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/documentos": api, "/exportacao": api, "/saude": api },
  },
  test: {
    environment: "jsdom",
    restoreMocks: true,
  },
});
