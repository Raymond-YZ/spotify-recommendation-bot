import { readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

/** The headers that Cloudflare adds to every page, so the preview and its tests obey them too. */
function siteHeaders(): Record<string, string> {
  const [, ...lines] = readFileSync("public/_headers", "utf8").trim().split("\n");
  return Object.fromEntries(
    lines.map((line) => line.trim().split(/: (.*)/, 2) as [string, string]),
  );
}

export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://localhost:8787" } },
  preview: { headers: siteHeaders() },
});
