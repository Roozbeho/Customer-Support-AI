import { createHash } from "node:crypto";
import { realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";

export const host = "127.0.0.1";
export const defaultPort = 4174;
export const instancePath = "/__architecture/instance";
const root = realpathSync(fileURLToPath(new URL("../", import.meta.url)));
export const instanceId = createHash("sha256").update(root).digest("hex");
