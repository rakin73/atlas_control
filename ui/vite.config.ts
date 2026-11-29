import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import { defineConfig } from "vitest/config";

const path = (relative: string) => fileURLToPath(new URL(relative, import.meta.url));

// Production builds may load only their own files and may make no network requests, so an
// opened report cannot be sent anywhere. The development server needs inline scripts and a
// websocket for hot reload, so the policy is added to builds only.
const contentSecurityPolicy: Plugin = {
  name: "atlas-content-security-policy",
  apply: "build",
  transformIndexHtml: () => [
    {
      tag: "meta",
      attrs: {
        "http-equiv": "Content-Security-Policy",
        content:
          "default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; base-uri 'none'; form-action 'none'",
      },
      injectTo: "head-prepend",
    },
  ],
};

export default defineConfig({
  plugins: [react(), contentSecurityPolicy],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    // The server may read this app and the committed examples only: never runs/ or the rest
    // of the repository.
    fs: { strict: true, allow: [path("."), path("../examples/screen")] },
  },
  preview: { host: "127.0.0.1", port: 4173, strictPort: true },
  // The bundle includes both example reports (about 260 kB of JSON).
  build: { modulePreload: { polyfill: false }, chunkSizeWarningLimit: 700 },
  test: { environment: "jsdom", setupFiles: "./src/test/setup.ts", restoreMocks: true },
});
