import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { once } from "node:events";
import {
  cpSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import test from "node:test";
import { inventory, repository, studio } from "../engine/extract.mjs";

async function until(get, stop, timeout) {
  const deadline = Date.now() + timeout;
  do {
    if (stop()) break;
    try {
      const current = get();
      if (current) return current;
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
    await sleep(120);
  } while (Date.now() < deadline);
  throw new Error(
    "Architecture watcher did not publish the expected snapshot.",
  );
}

test(
  "watcher publishes added and removed source entities and records Git history",
  { timeout: 60000 },
  async () => {
    const isolated = mkdtempSync(join(tmpdir(), "architecture-watch-"));
    const root = join(isolated, "repository");
    const out = join(isolated, "artifacts");
    mkdirSync(root);
    for (const path of inventory().files.keys()) {
      mkdirSync(dirname(join(root, path)), { recursive: true });
      cpSync(join(repository, path), join(root, path));
    }
    const git = (...args) =>
      execFileSync("git", args, { cwd: root, stdio: "ignore" });
    git("init", "--quiet");
    git("add", ".");
    git(
      "-c",
      "user.email=architecture-test@example.invalid",
      "-c",
      "user.name=Architecture Test",
      "commit",
      "-qm",
      "Synthetic watch fixture",
    );
    const snapshot = () =>
      JSON.parse(readFileSync(join(out, "public/architecture.json"), "utf8"));
    const id = "symbol:scripts/studio_watch_probe.py#studio_probe";
    const probe = join(root, "scripts/studio_watch_probe.py");
    const watcher = spawn(
      process.execPath,
      [join(studio, "engine/cli.mjs"), "watch"],
      {
        cwd: root,
        stdio: ["ignore", "ignore", "pipe"],
        env: {
          ...process.env,
          ARCHITECTURE_PYTHON:
            process.env.ARCHITECTURE_PYTHON ??
            join(repository, ".venv/bin/python"),
          ARCHITECTURE_REPOSITORY: root,
          ARCHITECTURE_ARTIFACTS: out,
        },
      },
    );
    const exited = once(watcher, "exit");
    let diagnostics = "";
    watcher.stderr.setEncoding("utf8").on("data", (chunk) => {
      diagnostics = (diagnostics + chunk).slice(-6000);
    });
    const stopped = () => watcher.exitCode !== null;
    try {
      const initial = await until(snapshot, stopped, 20000);
      assert.ok(!initial.entities.some((item) => item.id === id));
      writeFileSync(probe, "def studio_probe() -> int:\n    return 17\n");
      const updated = await until(
        () => {
          const value = snapshot();
          return value.entities.some((item) => item.id === id) ? value : null;
        },
        stopped,
        15000,
      );
      assert.equal(updated.coverage.changedAst, 1);
      rmSync(probe);
      const reverted = await until(
        () => {
          const value = snapshot();
          return value.fingerprint === initial.fingerprint &&
            value.extractedAt !== initial.extractedAt
            ? value
            : null;
        },
        stopped,
        15000,
      );
      assert.ok(!reverted.entities.some((item) => item.id === id));
      assert.equal(reverted.commit, initial.commit);
      const history = JSON.parse(
        readFileSync(join(out, "public/history/index.json"), "utf8"),
      );
      assert.deepEqual(
        history.map((item) => item.id),
        [initial.fingerprint.slice(0, 20), updated.fingerprint.slice(0, 20)],
      );
    } catch (error) {
      if (diagnostics) throw new Error(diagnostics.trim(), { cause: error });
      throw error;
    } finally {
      watcher.kill();
      await exited;
      rmSync(isolated, { recursive: true });
    }
  },
);
