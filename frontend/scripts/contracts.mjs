import { execFileSync } from "node:child_process";
import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";
import { format } from "prettier";

const root = new URL("../../", import.meta.url);
const python = new URL(".venv/bin/python", root);
const target = new URL("../src/api/generated.ts", import.meta.url);
const schema = execFileSync(
  fileURLToPath(python),
  [
    "-c",
    "import json; from support_ai.api import create_app; from support_ai.settings import Settings; print(json.dumps(create_app(Settings(_env_file=None)).openapi()))",
  ],
  { cwd: root, encoding: "utf8" },
);
const ast = await openapiTS(JSON.parse(schema), { alphabetize: true });
const header = "// Generated from FastAPI OpenAPI via npm run api:generate.\n";
const output = await format(header + astToString(ast), {
  parser: "typescript",
});

if (process.argv.includes("--check")) {
  if (output !== (await readFile(target, "utf8"))) {
    console.error(
      "OpenAPI changed. Run npm --prefix frontend run api:generate.",
    );
    process.exitCode = 1;
  }
} else {
  await writeFile(target, output);
}
