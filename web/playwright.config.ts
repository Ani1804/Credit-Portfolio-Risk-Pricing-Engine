import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: { baseURL: "http://127.0.0.1:3100" },
  webServer: {
    // static export served by a plain file server; Playwright starts and stops it
    command: "python3 -m http.server 3100 --bind 127.0.0.1 --directory out",
    url: "http://127.0.0.1:3100/",
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
