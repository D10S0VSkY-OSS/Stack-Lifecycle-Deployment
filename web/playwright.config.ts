import { defineConfig } from "@playwright/test";

/** End-to-end paths against a running web (E2E_BASE_URL) and API; never started here. */
export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:3200", locale: "es-ES" },
  reporter: "list",
});
