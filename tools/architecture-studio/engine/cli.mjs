import {
  existsSync,
  mkdirSync,
  readFileSync,
  readdirSync,
  renameSync,
  writeFileSync,
  unlinkSync,
  statSync,
  rmdirSync,
} from "node:fs";
import { join, resolve } from "node:path";
import { extract, inventory, studio } from "./extract.mjs";
import { compare, validate } from "./schema.mjs";

const out = process.env.ARCHITECTURE_ARTIFACTS
  ? resolve(process.env.ARCHITECTURE_ARTIFACTS)
  : studio;
const cacheDir = join(out, ".cache");
const cacheFile = join(cacheDir, "index.json");
const lock = join(cacheDir, "extraction.lock");
const current = join(out, "public", "architecture.json");
const history = join(out, "public", "history");
const manifest = join(history, "index.json");
const statusFile = join(history, "status.json");
const read = (file) => JSON.parse(readFileSync(file, "utf8"));
function atomic(file, data) {
  const temporary = file + "." + process.pid + ".tmp";
  writeFileSync(temporary, JSON.stringify(data));
  renameSync(temporary, file);
}

function generateUnderLock(force) {
  const scan = inventory();
  if (
    !force &&
    existsSync(current) &&
    read(current).fingerprint === scan.identity
  )
    return null;
  let previous;
  try {
    previous = read(cacheFile);
  } catch {
    previous = {};
  }
  const { result, cache } = extract(scan, previous);
  mkdirSync(history, { recursive: true });
  atomic(cacheFile, cache);
  const name = result.fingerprint.slice(0, 20);
  atomic(join(history, name + ".json"), result);
  const old = existsSync(manifest) ? read(manifest) : [];
  const entries = [
    {
      id: name,
      commit: result.commit,
      extractedAt: result.extractedAt,
      entities: result.entities.length,
      relationships: result.relationships.length,
    },
    ...old.filter((item) => item.id !== name),
  ].slice(0, 12);
  atomic(manifest, entries);
  atomic(current, result);
  atomic(statusFile, { checkedAt: result.extractedAt, error: null });
  for (const entry of readdirSync(history)) {
    if (
      /^[a-f0-9]{20}\.json$/.test(entry) &&
      !entries.some((item) => item.id + ".json" === entry)
    )
      unlinkSync(join(history, entry));
  }
  console.log(
    `Indexed ${result.coverage.files} files · ${result.entities.length} entities · ${result.relationships.length} relationships · ${result.coverage.elapsedMs} ms`,
  );
  return result;
}

export function generate(force = false) {
  mkdirSync(cacheDir, { recursive: true });
  try {
    mkdirSync(lock);
  } catch (error) {
    if (error.code !== "EEXIST") throw error;
    if (
      Date.now() - statSync(lock, { throwIfNoEntry: false })?.mtimeMs >
      120000
    ) {
      try {
        rmdirSync(lock);
      } catch (race) {
        if (race.code !== "ENOENT") throw race;
      }
    }
    return null;
  }
  try {
    return generateUnderLock(force);
  } finally {
    rmdirSync(lock);
  }
}

const action = process.argv[2];
try {
  if (action === "generate") {
    if (!generate(process.argv.includes("--force")))
      console.log("Architecture is current.");
  } else if (action === "watch") {
    let lastError;
    const tick = () => {
      try {
        generate();
        if (lastError)
          atomic(statusFile, {
            checkedAt: new Date().toISOString(),
            error: null,
          });
        lastError = undefined;
      } catch (error) {
        if (error.message !== lastError) {
          console.error("Architecture extraction failed:", error.message);
          mkdirSync(history, { recursive: true });
          atomic(statusFile, {
            checkedAt: new Date().toISOString(),
            error:
              "Extraction failed. The last valid snapshot is still displayed.",
          });
        }
        lastError = error.message;
      }
    };
    tick();
    setInterval(tick, 2500);
  } else if (action === "validate") {
    const scan = inventory();
    const model = read(current);
    const errors = validate(model, scan.sourceLines);
    if (model.fingerprint !== scan.identity)
      errors.push("Architecture is stale. Run architecture:generate.");
    console.log(
      JSON.stringify(
        {
          errors,
          entities: model.entities.length,
          relationships: model.relationships.length,
          findings: model.findings.length,
          unresolved: model.unresolved.length,
          coverage: model.coverage,
        },
        null,
        2,
      ),
    );
    process.exitCode = errors.length ? 1 : 0;
  } else if (action === "diff") {
    const ids = read(manifest);
    const input = (id) =>
      /^[a-f0-9]{20}$/.test(id ?? "")
        ? read(join(history, id + ".json"))
        : read(id);
    const before = process.argv[3] ?? ids[1]?.id;
    const after = process.argv[4] ?? ids[0]?.id;
    if (!before || !after)
      throw new Error(
        "Provide two JSON paths or snapshot IDs. Generate a second version to compare history.",
      );
    console.log(JSON.stringify(compare(input(before), input(after)), null, 2));
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
