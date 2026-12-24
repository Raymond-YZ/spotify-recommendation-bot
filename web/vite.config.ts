import { readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

/** The headers that Cloudflare adds to every page, so the preview and its tests obey them too. */
function siteHeaders(): Record<string, string> {
  const [everyPage = ""] = readFileSync("public/_headers", "utf8").split("\n\n");
  return Object.fromEntries(
    everyPage
      .split("\n")
      .slice(1)
      .map((line) => line.trim().split(/: (.*)/, 2) as [string, string]),
  );
}

export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://localhost:8787" } },
  preview: { headers: siteHeaders() },
});
