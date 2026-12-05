import { spawn, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

import { parseArgs } from "node:util";
import { defaultPort, host, instanceId, instancePath } from "./instance.mjs";

const { values } = parseArgs({ options: { port: { type: "string" } } });
const port = values.port ?? String(defaultPort);
if (!/^\d+$/.test(port) || Number(port) < 1 || Number(port) > 65535) {
  console.error("Choose a port between 1 and 65535.");
  process.exit(1);
}
const url = `http://${host}:${port}`;
const existing = await fetch(url + instancePath, {
  redirect: "manual",
  signal: AbortSignal.timeout(1000),
}).catch(() => undefined);
if (existing?.headers.get("x-architecture-studio-instance") === instanceId) {
  console.log(`Architecture Studio is already running at ${url}/`);
  process.exit(0);
}
if (existing) {
  console.error(
    `Port ${port} is occupied. Start the studio on a free port with npm run architecture:dev -- --port <port>.`,
  );
  process.exit(1);
}

const engine = fileURLToPath(new URL("./cli.mjs", import.meta.url));
const vite = fileURLToPath(
  new URL("../node_modules/vite/bin/vite.js", import.meta.url),
);
const generation = spawnSync(process.execPath, [engine, "generate"], {
  stdio: "inherit",
});
if (generation.status !== 0) process.exit(generation.status ?? 1);
const watcher = spawn(process.execPath, [engine, "watch"], {
  stdio: "inherit",
});
const server = spawn(process.execPath, [vite, "--port", port], {
  stdio: "inherit",
});
for (const event of ["SIGINT", "SIGTERM"])
  process.on(event, () => {
    watcher.kill(event);
    server.kill(event);
  });
server.on("exit", (code) => {
  watcher.kill();
  process.exitCode = code ?? 0;
});
