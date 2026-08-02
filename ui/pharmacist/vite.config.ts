import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const proxy = (port: number, prefix: string, targetPrefix: string) => ({
  target: `http://127.0.0.1:${port}`,
  changeOrigin: true,
  rewrite: (path: string) => path.replace(new RegExp(`^/api/${prefix}`), targetPrefix),
});

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      "/api/review": proxy(8007, "review", "/v1/review"),
      "/api/intake": proxy(8001, "intake", "/v1/prescriptions"),
      "/api/validation": proxy(8003, "validation", "/v1/validation"),
      "/api/patients": proxy(8004, "patients", "/v1/patients"),
      "/api/eligibility": proxy(8005, "eligibility", "/v1/eligibility"),
      "/api/prior-auth": proxy(8006, "prior-auth", "/v1/prior-auth"),
      "/api/shipping": proxy(8008, "shipping", "/v1/shipping"),
      "/api/pipeline": proxy(8009, "pipeline", "/v1/pipeline"),
      "/api/audit": proxy(8010, "audit", "/v1/audit"),
      "/api/chat": proxy(8011, "chat", "/v1/chat"),
    },
  },
});
