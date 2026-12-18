import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react-swc";
import tailwindcss from "@tailwindcss/vite";

const localMockDataModule = "virtual:rp-local-mock-data";
const resolvedLocalMockDataModule = `\0${localMockDataModule}`;

function localMockDataPlugin(): Plugin {
  let command: "serve" | "build" = "build";
  const dataPath = fileURLToPath(
    new URL("../testdata/frontend-mock/rp-frontend-data.json", import.meta.url),
  );

  return {
    name: "rp-local-mock-data",
    configResolved(config: { command: "serve" | "build" }) {
      command = config.command;
    },
    resolveId(id: string) {
      if (id === localMockDataModule) return resolvedLocalMockDataModule;
    },
    async load(id: string) {
      if (id !== resolvedLocalMockDataModule) return;
      if (command !== "serve") return "export default {};";

      this.addWatchFile(dataPath);
      try {
        const source = await readFile(dataPath, "utf8");
        return `export default ${JSON.stringify(JSON.parse(source))};`;
      } catch (error) {
        if (error instanceof Error && "code" in error && error.code === "ENOENT") {
          return "export default null;";
        }
        throw error;
      }
    },
  };
}

// Backend target for the dev proxy. Override with VITE_PROXY_TARGET inside
// docker-compose (e.g. http://rp-backend:5001); defaults to local dev.
const proxyTarget = process.env.VITE_PROXY_TARGET ?? "http://localhost:5001";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss(), localMockDataPlugin()],
  server: {
    host: true, // listen on 0.0.0.0 so the container is reachable
    port: 5000,
    strictPort: true,
    // Forward API/Sonolus calls to the FastAPI backend during dev.
    proxy: {
      "/api": { target: proxyTarget, changeOrigin: true },
      "/sonolus": { target: proxyTarget, changeOrigin: true },
    },
    // Bind-mounted source on Windows/Docker Desktop doesn't propagate native
    // fs change events into the container, so HMR needs polling instead.
    watch: { usePolling: true, interval: 300 },
  },
  preview: {
    host: true,
    port: 5000,
    strictPort: true,
  },
});
