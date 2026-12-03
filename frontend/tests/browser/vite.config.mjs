import { defineConfig } from "vite";

// Only for the disposable browser acceptance server; never used by normal Vite/dev builds.
const target = process.env.BROWSER_TEST_BACKEND;
if (!target || !/^http:\/\/127\.0\.0\.1:[0-9]+$/.test(target)) {
  throw new Error("Browser acceptance requires a loopback Django live server");
}
export default defineConfig({
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": { target, changeOrigin: false } },
  },
});
