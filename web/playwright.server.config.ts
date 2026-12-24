import { defineConfig, devices } from "@playwright/test";

const PORT = 8790;

/** Runs the page against the real engine and API. Only the music services are invented. */
export default defineConfig({
  testDir: "e2e-server",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  // Lookups take turns, one a second, so tests with new artists wait for each other.
  expect: { timeout: 20_000 },
  use: {
    baseURL: `http://localhost:${PORT}`,
    launchOptions: { executablePath: process.env.CHROMIUM_PATH },
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "phone", use: { ...devices["Pixel 7"] } },
  ],
  webServer: {
    command: `npm run build && uv run --locked --extra web python ../tests/server/page_server.py ${PORT}`,
    port: PORT,
    reuseExistingServer: !process.env.CI,
  },
});
