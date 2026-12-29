import { resolve } from "node:path";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vitest/config";

const source = resolve(import.meta.dirname, "cast_svelte/static/src");

export default defineConfig({
  plugins: [svelte({ configFile: false })],
  root: source,
  // Everything below the root is part of the Python package, so caches and tests live outside.
  cacheDir: resolve(import.meta.dirname, "node_modules/.vite"),
  base: "/static/",
  server: {
    host: "localhost",
    port: 5173,
    strictPort: true,
    // Django serves the page, so addresses inside stylesheets (the fonts) must name this server.
    origin: "http://localhost:5173",
    cors: true,
  },
  // Vitest needs the browser build of Svelte to mount components.
  resolve: process.env.VITEST ? { conditions: ["browser"] } : undefined,
  experimental: {
    // Django serves the bundle below STATIC_URL + "cast_svelte/", so files must find each other
    // relative to themselves.
    renderBuiltUrl() {
      return { relative: true };
    },
  },
  build: {
    target: "es2022",
    // `light-dark()` must stay as it is: a rewritten one would not follow `color-scheme` on the footer.
    cssTarget: ["chrome123", "firefox120", "safari17.5"],
    outDir: resolve(import.meta.dirname, "cast_svelte/static/cast_svelte"),
    assetsDir: "",
    manifest: "manifest.json",
    emptyOutDir: true,
    assetsInlineLimit: 0,
    rollupOptions: {
      input: { main: resolve(source, "js/main.ts") },
    },
  },
  test: {
    globals: true,
    environment: "jsdom",
    dir: resolve(import.meta.dirname, "tests/js"),
    include: ["**/*.test.ts"],
  },
});
