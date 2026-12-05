import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";
import {
  defaultPort,
  host,
  instanceId,
  instancePath,
} from "./engine/instance.mjs";

const root = fileURLToPath(new URL(".", import.meta.url));
const refreshScript = fileURLToPath(
  new URL("./engine/cli.mjs", import.meta.url),
);
export default defineConfig({
  server: {
    host,
    port: defaultPort,
    strictPort: true,
    cors: false,
    fs: {
      allow: [root],
      deny: ["**/.env*", "**/.git/**", "**/.cache/**", "**/engine/**"],
    },
    watch: {
      ignored: [
        "**/public/architecture.json",
        "**/public/history/**",
        "**/.cache/**",
      ],
    },
  },
  preview: { host, port: defaultPort, strictPort: true },
  plugins: [
    tailwindcss(),
    {
      name: "local-extraction",
      configureServer(server) {
        server.middlewares.use(instancePath, (request, response) => {
          if (request.method !== "GET") {
            response.writeHead(405).end();
            return;
          }
          response
            .writeHead(204, { "X-Architecture-Studio-Instance": instanceId })
            .end();
        });
        let running = false;
        server.middlewares.use(
          "/__architecture/refresh",
          (request, response) => {
            if (
              request.method !== "POST" ||
              request.headers["x-architecture-studio"] !== "refresh" ||
              (request.headers.origin &&
                request.headers.origin !== `http://${request.headers.host}`)
            ) {
              response.writeHead(403).end();
              return;
            }
            if (running) {
              response.writeHead(409).end();
              return;
            }
            running = true;
            const child = spawn(process.execPath, [refreshScript, "generate"], {
              cwd: root,
              stdio: "ignore",
            });
            child.once("error", () => {
              running = false;
              response.writeHead(500).end();
            });
            child.once("exit", (code) => {
              running = false;
              response.writeHead(code === 0 ? 204 : 500).end();
            });
          },
        );
      },
    },
  ],
});
